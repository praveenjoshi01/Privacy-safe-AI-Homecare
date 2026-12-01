-- Schema of the Postgres audit log. Safe to run again.
--
-- Append only, enforced here and not in Python (decision G8):
--   audit_event_append_only (trigger, error code HC003)  refuses UPDATE and DELETE
--   audit_event_no_truncate (trigger, error code HC003)  refuses TRUNCATE
-- Each row keeps the FHIR AuditEvent in `resource`; `who`, `action`, `what`
-- and `recorded` are copied out for queries, and a check ties them together.

create table if not exists audit_event (
    seq bigserial primary key,
    recorded timestamptz not null,
    who text not null,
    action text not null,
    what text not null,
    resource jsonb not null,
    constraint audit_event_resource_matches_columns check (
        resource ->> 'resourceType' = 'AuditEvent'
        and resource #>> '{agent,0,who,reference}' = 'Practitioner/' || who
        and resource #>> '{subtype,0,code}' = action
        and resource #>> '{entity,0,what,identifier,value}' = what
        and (resource ->> 'recorded')::timestamptz = recorded
    )
);

create or replace function audit_event_append_only() returns trigger language plpgsql as $$
begin
    raise exception 'the audit log is append only (% refused)', tg_op using errcode = 'HC003';
end $$;

drop trigger if exists audit_event_append_only on audit_event;
create trigger audit_event_append_only before update or delete on audit_event
    for each row execute function audit_event_append_only();

drop trigger if exists audit_event_no_truncate on audit_event;
create trigger audit_event_no_truncate before truncate on audit_event
    for each statement execute function audit_event_append_only();
