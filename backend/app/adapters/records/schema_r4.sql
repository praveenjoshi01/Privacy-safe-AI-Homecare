-- Schema of the Postgres FHIR R4 record store. Safe to run again.
--
-- Every row keeps the full FHIR resource in `resource` (jsonb). A few columns
-- are copied out of it for lookups and so the database can enforce the rules
-- itself. The checks below tie the columns to the JSON, so they cannot drift.
--
-- The approval rule (decision G5) lives in the entry table, not in Python:
--   entry_approval_complete        a final entry has an approver and a time
--   entry_approver_is_author       whoever approves is the author of the entry (rule 4)
--   entry_approver_only_when_final only a final entry has an approver
--   entry_resource_matches_columns the FHIR JSON says what the columns say
--   entry_status_known             status is preliminary, final or entered-in-error
--   entry_frozen (trigger)         a final or entered-in-error entry is never changed,
--                                  and no entry is ever deleted
--   entry_provenance_frozen        the same for the sources of such an entry
-- Error codes raised by the triggers: HC001 (frozen), HC002 (delete).

create table if not exists patient (
    id text primary key,
    resource jsonb not null
);

create table if not exists practitioner (
    id text primary key,
    login_name text not null unique,
    resource jsonb not null
);

create table if not exists practitioner_role (
    practitioner_id text primary key references practitioner (id),
    resource jsonb not null
);

create table if not exists encounter (
    id text primary key,
    patient_id text not null references patient (id),
    practitioner_id text not null references practitioner (id),
    started_at timestamptz not null,
    resource jsonb not null
);

create table if not exists task (
    id text primary key,
    patient_id text not null references patient (id),
    status text not null,
    resource jsonb not null
);

-- Composition of type nursing-entry.
create table if not exists entry (
    id text primary key,
    patient_id text not null references patient (id),
    encounter_id text not null references encounter (id),
    author_id text not null references practitioner (id),
    status text not null,
    created_at timestamptz not null,
    approved_by text references practitioner (id),
    approved_at timestamptz,
    resource jsonb not null,
    constraint entry_status_known
        check (status in ('preliminary', 'final', 'entered-in-error')),
    constraint entry_approval_complete
        check (status <> 'final' or (approved_by is not null and approved_at is not null)),
    constraint entry_approver_only_when_final
        check (status = 'final' or (approved_by is null and approved_at is null)),
    constraint entry_resource_matches_columns check (
        resource ->> 'resourceType' = 'Composition'
        and resource ->> 'id' = id
        and resource ->> 'status' = status
        and coalesce('Practitioner/' || approved_by, '')
            = coalesce(resource #>> '{attester,0,party,reference}', '')
        and approved_at is not distinct from (resource #>> '{attester,0,time}')::timestamptz
    )
);
create index if not exists entry_patient_idx on entry (patient_id, status);
create index if not exists entry_encounter_idx on entry (encounter_id);

-- Provenance of an entry: which source each sentence cites, and the model used.
-- Inserted before its entry (the reference is checked at commit).
create table if not exists entry_provenance (
    entry_id text primary key,
    resource jsonb not null,
    constraint entry_provenance_entry_fk foreign key (entry_id)
        references entry (id) deferrable initially deferred
);

-- Composition of type handover.
create table if not exists handover (
    id text primary key,
    patient_id text not null references patient (id),
    created_at timestamptz not null,
    resource jsonb not null
);
create index if not exists handover_patient_idx on handover (patient_id, created_at);

create or replace function entry_frozen() returns trigger language plpgsql as $$
begin
    if tg_op = 'DELETE' then
        raise exception 'entry % cannot be deleted', old.id using errcode = 'HC002';
    end if;
    if old.status <> 'preliminary' then
        raise exception 'entry % is % and can no longer be changed', old.id, old.status
            using errcode = 'HC001';
    end if;
    return new;
end $$;

drop trigger if exists entry_frozen on entry;
create trigger entry_frozen before update or delete on entry
    for each row execute function entry_frozen();

create or replace function entry_provenance_frozen() returns trigger language plpgsql as $$
declare
    parent_status text;
    parent_id text := coalesce(old.entry_id, new.entry_id);
begin
    select status into parent_status from entry where id = parent_id;
    if parent_status is not null and parent_status <> 'preliminary' then
        raise exception 'entry % is % and can no longer be changed', parent_id, parent_status
            using errcode = 'HC001';
    end if;
    return coalesce(new, old);
end $$;

drop trigger if exists entry_provenance_frozen on entry_provenance;
create trigger entry_provenance_frozen before insert or update or delete on entry_provenance
    for each row execute function entry_provenance_frozen();

-- Rule 4, added in Wave 2. `create table if not exists` does not touch an
-- existing table, so the check is added separately.
alter table entry drop constraint if exists entry_approver_is_author;
alter table entry add constraint entry_approver_is_author
    check (approved_by is null or approved_by = author_id);
