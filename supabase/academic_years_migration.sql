-- TEACH-OPT v7: Academic Year CRUD
create table if not exists public.academic_years (
 id uuid primary key default gen_random_uuid(),
 start_year integer not null check(start_year between 2000 and 2098),
 end_year integer not null check(end_year = start_year + 1),
 notes text,
 is_active boolean not null default false,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 unique(start_year, end_year)
);

create unique index if not exists academic_years_one_active_idx
 on public.academic_years ((is_active))
 where is_active = true;

alter table public.academic_years enable row level security;

drop policy if exists academic_years_read on public.academic_years;
create policy academic_years_read on public.academic_years
 for select to authenticated using (true);

drop policy if exists academic_years_admin_write on public.academic_years;
create policy academic_years_admin_write on public.academic_years
 for all to authenticated using (public.is_admin())
 with check (public.is_admin());

insert into public.academic_years(start_year,end_year,notes,is_active)
values (2026,2027,'Tahun ajaran awal TEACH-OPT',true)
on conflict(start_year,end_year) do nothing;
