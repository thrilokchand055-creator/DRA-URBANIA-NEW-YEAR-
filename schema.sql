-- DRA Urbania New Year 2027 - Supabase schema. Run once in Supabase > SQL Editor.
create extension if not exists pgcrypto;

-- 1. apartments (master list)
create table if not exists apartments (
  id           bigint generated always as identity primary key,
  block        text not null,
  wing         text not null,
  house_number text not null,
  is_active    boolean not null default true,
  constraint apartments_flat_key unique (block, wing, house_number)
);

-- 2. registrations
create sequence if not exists registration_seq start 1001;
create table if not exists registrations (
  id                     uuid primary key default gen_random_uuid(),
  registration_number    text not null unique default ('DRA27-' || nextval('registration_seq')),
  block                  text not null,
  wing                   text not null,
  house_number           text not null,
  contribution_amount    numeric(10,2) not null default 500 check (contribution_amount = 500),
  payment_method         text not null default 'UPI',
  upi_transaction_id     text check (upi_transaction_id ~ '^[0-9]{12}$'),   -- null when resident has not paid yet
  payment_screenshot_url text,
  payment_status         text not null default 'Pending Verification'
                         check (payment_status in ('Not Paid','Pending Verification','Verified','Rejected')),
  dinner_attending       boolean not null,
  food_preference        text check (food_preference in ('Vegetarian','Non-Vegetarian','Both')),
  dinner_member_count    int not null default 0 check (dinner_member_count between 0 and 100),
  vegetarian_count       int not null default 0 check (vegetarian_count >= 0),
  non_vegetarian_count   int not null default 0 check (non_vegetarian_count >= 0),
  created_at             timestamptz not null default now(),
  updated_at             timestamptz not null default now(),
  constraint registrations_flat_key unique (block, wing, house_number),
  constraint registrations_utr_key  unique (upi_transaction_id),
  constraint registrations_apartment_fk foreign key (block, wing, house_number)
    references apartments (block, wing, house_number),
  constraint registrations_payment_chk check ((upi_transaction_id is null) = (payment_status = 'Not Paid')),
  constraint registrations_dinner_chk check (
    (dinner_attending = false and food_preference is null and dinner_member_count = 0
       and vegetarian_count = 0 and non_vegetarian_count = 0)
    or
    (dinner_attending = true and food_preference is not null and dinner_member_count >= 1
       and vegetarian_count + non_vegetarian_count = dinner_member_count)
  )
);
create index if not exists registrations_status_idx  on registrations (payment_status);
create index if not exists registrations_created_idx on registrations (created_at desc);
create index if not exists registrations_dinner_idx  on registrations (dinner_attending, food_preference);

create or replace function set_updated_at() returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
drop trigger if exists registrations_updated on registrations;
create trigger registrations_updated before update on registrations
  for each row execute function set_updated_at();

-- 3. payment_logs
create table if not exists payment_logs (
  id                    bigint generated always as identity primary key,
  registration_id       uuid not null references registrations(id) on delete cascade,
  amount                numeric(10,2) not null,
  transaction_reference text not null,
  payment_status        text not null,
  verified_by           text,
  verified_at           timestamptz,
  created_at            timestamptz not null default now()
);
create index if not exists payment_logs_reg_idx on payment_logs (registration_id);

-- 4. admin_users (password_hash format: pbkdf2$<iterations>$<salt>$<hex>)
create table if not exists admin_users (
  id            bigint generated always as identity primary key,
  username      text not null unique,
  role          text not null default 'viewer' check (role in ('superadmin','verifier','viewer')),
  password_hash text not null,
  is_active     boolean not null default true
);

-- 5. audit_logs (every admin change)
create table if not exists audit_logs (
  id              bigint generated always as identity primary key,
  actor           text not null,
  action          text not null,
  registration_id uuid,
  old_data        jsonb,
  new_data        jsonb,
  created_at      timestamptz not null default now()
);

-- Atomic, server-side submission: validates the flat, inserts registration + payment log in ONE transaction.
create or replace function submit_registration(
  p_block text, p_wing text, p_house text, p_utr text, p_screenshot text,
  p_dinner boolean, p_food text, p_count int, p_veg int, p_nonveg int
) returns text language plpgsql security definer set search_path = public as $$
declare v_id uuid; v_no text;
begin
  if not exists (select 1 from apartments
                 where block = p_block and wing = p_wing and house_number = p_house and is_active) then
    raise exception 'INVALID_APARTMENT';
  end if;
  insert into registrations (block, wing, house_number, upi_transaction_id, payment_screenshot_url,
                             payment_status, dinner_attending, food_preference, dinner_member_count,
                             vegetarian_count, non_vegetarian_count)
  values (p_block, p_wing, p_house, p_utr, p_screenshot,
          case when p_utr is null then 'Not Paid' else 'Pending Verification' end,
          p_dinner, case when p_dinner then p_food end,
          case when p_dinner then p_count else 0 end,
          case when p_dinner then p_veg else 0 end,
          case when p_dinner then p_nonveg else 0 end)
  returning id, registration_number into v_id, v_no;
  if p_utr is not null then
    insert into payment_logs (registration_id, amount, transaction_reference, payment_status)
    values (v_id, 500, p_utr, 'Pending Verification');
  end if;
  return v_no;
end $$;
revoke all on function submit_registration(text,text,text,text,text,boolean,text,int,int,int) from public, anon, authenticated;
grant execute on function submit_registration(text,text,text,text,text,boolean,text,int,int,int) to service_role;

-- Row Level Security: enabled with NO policies for anon/authenticated => the public API can read/write nothing.
-- Only the Streamlit server (service_role key, kept in Streamlit secrets) can access data.
alter table apartments    enable row level security;
alter table registrations enable row level security;
alter table payment_logs  enable row level security;
alter table admin_users   enable row level security;
alter table audit_logs    enable row level security;
revoke all on apartments, registrations, payment_logs, admin_users, audit_logs from anon, authenticated;

-- Private storage bucket for payment screenshots (no public policies; app uses signed URLs)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('payment-screenshots', 'payment-screenshots', false, 5242880, array['image/jpeg','image/png','image/webp'])
on conflict (id) do nothing;
