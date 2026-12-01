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
--
-- The handover rules (Wave 3), in handover and handover_entry:
--   handover_entry_approved (trigger)   a handover lists approved entries of its own client only
--   handover_entries_match_resource     the entries in the FHIR JSON are exactly the linked ones
--   handover_frozen (trigger)           the only update is the acknowledgement, once; no delete
--   handover_entry_immutable (trigger)  the list of entries never changes
--   handover_acknowledgement_complete   acknowledged by and at come together
--   handover_resource_matches_columns   the FHIR JSON says what the columns say
--
-- Error codes raised by the triggers: HC001 (entry frozen), HC002 (entry delete),
-- HC004 (handover frozen), HC005 (handover lists an entry that is not approved),
-- HC006 (handover JSON and its entry links disagree).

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
alter table handover add column if not exists acknowledged_by text references practitioner (id);
alter table handover add column if not exists acknowledged_at timestamptz;

-- A database made before Wave 3 has the acknowledgement only in the JSON.
update handover set
    acknowledged_by = substring(resource #>> '{attester,0,party,reference}' from 14),
    acknowledged_at = (resource #>> '{attester,0,time}')::timestamptz
where acknowledged_by is null and resource #>> '{attester,0,time}' is not null;

alter table handover drop constraint if exists handover_acknowledgement_complete;
alter table handover add constraint handover_acknowledgement_complete
    check ((acknowledged_by is null) = (acknowledged_at is null));
alter table handover drop constraint if exists handover_resource_matches_columns;
alter table handover add constraint handover_resource_matches_columns check (
    resource ->> 'resourceType' = 'Composition'
    and resource ->> 'id' = id
    and coalesce('Practitioner/' || acknowledged_by, '')
        = coalesce(resource #>> '{attester,0,party,reference}', '')
    and acknowledged_at is not distinct from (resource #>> '{attester,0,time}')::timestamptz
);

-- The entries a handover is built from, in order.
create table if not exists handover_entry (
    handover_id text not null references handover (id),
    position integer not null,
    entry_id text not null references entry (id),
    primary key (handover_id, position)
);

-- A database made before Wave 3 has the entries only in the JSON.
insert into handover_entry (handover_id, position, entry_id)
select h.id, t.n - 1, regexp_replace(t.r #>> '{}', '^Composition/', '')
from handover h,
     jsonb_path_query(h.resource, '$.section[*] ? (@.title == "entries").entry[*].reference')
         with ordinality as t(r, n)
where not exists (select 1 from handover_entry x where x.handover_id = h.id)
  and exists (select 1 from entry e where e.id = regexp_replace(t.r #>> '{}', '^Composition/', ''));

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

-- Handover rules (Wave 3).

create or replace function handover_entry_approved() returns trigger language plpgsql as $$
declare
    entry_status text;
    entry_patient text;
    handover_patient text;
begin
    select status, patient_id into entry_status, entry_patient from entry where id = new.entry_id;
    select patient_id into handover_patient from handover where id = new.handover_id;
    if entry_status is distinct from 'final' then
        raise exception 'entry % is not approved and cannot be in a handover', new.entry_id
            using errcode = 'HC005';
    end if;
    if entry_patient is distinct from handover_patient then
        raise exception 'entry % belongs to another client', new.entry_id using errcode = 'HC005';
    end if;
    return new;
end $$;

drop trigger if exists handover_entry_approved on handover_entry;
create trigger handover_entry_approved before insert on handover_entry
    for each row execute function handover_entry_approved();

create or replace function handover_entry_immutable() returns trigger language plpgsql as $$
begin
    raise exception 'the entries of a handover never change' using errcode = 'HC004';
end $$;

drop trigger if exists handover_entry_immutable on handover_entry;
create trigger handover_entry_immutable before update or delete on handover_entry
    for each row execute function handover_entry_immutable();

create or replace function handover_frozen() returns trigger language plpgsql as $$
begin
    if tg_op = 'DELETE' then
        raise exception 'handover % cannot be deleted', old.id using errcode = 'HC004';
    end if;
    if old.acknowledged_by is not null then
        raise exception 'handover % is acknowledged and can no longer be changed', old.id
            using errcode = 'HC004';
    end if;
    if new.acknowledged_by is null
       or new.id <> old.id or new.patient_id <> old.patient_id
       or new.created_at <> old.created_at
       or (new.resource - 'attester') <> (old.resource - 'attester') then
        raise exception 'the only change allowed to handover % is its acknowledgement', old.id
            using errcode = 'HC004';
    end if;
    return new;
end $$;

drop trigger if exists handover_frozen on handover;
create trigger handover_frozen before update or delete on handover
    for each row execute function handover_frozen();

-- Checked at commit, after the links were inserted.
create or replace function handover_entries_match_resource() returns trigger language plpgsql as $$
declare
    listed text[];
    linked text[];
begin
    select coalesce(array_agg(regexp_replace(r #>> '{}', '^Composition/', '') order by n), '{}')
        into listed
        from jsonb_path_query(new.resource,
            '$.section[*] ? (@.title == "entries").entry[*].reference') with ordinality as t(r, n);
    select coalesce(array_agg(entry_id order by position), '{}') into linked
        from handover_entry where handover_id = new.id;
    if listed <> linked then
        raise exception 'handover % lists entries that are not the ones linked to it', new.id
            using errcode = 'HC006';
    end if;
    return null;
end $$;

drop trigger if exists handover_entries_match_resource on handover;
create constraint trigger handover_entries_match_resource after insert on handover
    deferrable initially deferred for each row execute function handover_entries_match_resource();
