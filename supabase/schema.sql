create table if not exists users (
  id           bigint generated always as identity primary key,
  workos_id    text not null unique,
  email        text not null,
  name         text,
  first_seen   timestamptz not null default now(),
  last_seen    timestamptz not null default now(),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create table if not exists usage_events (
  id           bigint generated always as identity primary key,
  workos_id    text not null,
  email        text not null,
  event_type   text not null,
  playbook     text not null,
  path         text,
  ref          text not null,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create index if not exists usage_events_workos_id_idx on usage_events (workos_id);
create index if not exists usage_events_created_at_idx on usage_events (created_at);

create or replace function set_updated_at() returns trigger as $$
begin
  new.updated_at = now();
  return new;
end;
$$ language plpgsql;

drop trigger if exists users_set_updated_at on users;
create trigger users_set_updated_at before update on users
  for each row execute function set_updated_at();

drop trigger if exists usage_events_set_updated_at on usage_events;
create trigger usage_events_set_updated_at before update on usage_events
  for each row execute function set_updated_at();
