-- TEACH-OPT v2: role-based access control.
-- Jalankan di Supabase SQL Editor. Administrator pertama dipromosikan manual setelah signup.

create extension if not exists pgcrypto;

create table if not exists public.profiles (
 id uuid primary key references auth.users(id) on delete cascade,
 username text unique not null,
 email text unique,
 role text not null default 'guest' check(role in ('administrator','guest')),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);

alter table public.profiles add column if not exists email text unique;

create table if not exists public.teachers(
 id uuid primary key default gen_random_uuid(), name text not null,
 nip text unique, employment_status text, is_active boolean not null default true,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists public.subjects(
 id uuid primary key default gen_random_uuid(), code text unique, name text not null,
 category text not null check(category in ('general','elective')), created_at timestamptz not null default now()
);
create table if not exists public.teacher_competencies(
 id uuid primary key default gen_random_uuid(), teacher_id uuid not null references public.teachers(id) on delete cascade,
 subject_id uuid not null references public.subjects(id) on delete cascade,
 created_at timestamptz not null default now(), unique(teacher_id,subject_id)
);
create table if not exists public.teaching_assignments(
 id uuid primary key default gen_random_uuid(), teacher_id uuid not null references public.teachers(id),
 subject_id uuid not null references public.subjects(id), grade text not null check(grade in ('X','XI','XII')),
 assignment_type text not null check(assignment_type in ('general','elective')), group_code text,
 jp integer not null check(jp>0), is_locked boolean not null default true, created_at timestamptz not null default now(),
 check(not(grade='XI' and assignment_type='elective'))
);
create table if not exists public.simulation_scenarios(
 id uuid primary key default gen_random_uuid(), name text not null, grade text not null default 'XI' check(grade='XI'),
 status text not null default 'draft' check(status in ('draft','reviewed','approved','archived')),
 notes text, created_at timestamptz not null default now()
);
create table if not exists public.simulation_demands(
 id uuid primary key default gen_random_uuid(), scenario_id uuid not null references public.simulation_scenarios(id) on delete cascade,
 subject_id uuid not null references public.subjects(id), student_count integer not null check(student_count>=0),
 created_at timestamptz not null default now(), unique(scenario_id,subject_id)
);
create table if not exists public.simulation_allocations(
 id uuid primary key default gen_random_uuid(), scenario_id uuid not null references public.simulation_scenarios(id) on delete cascade,
 teacher_id uuid not null references public.teachers(id), subject_id uuid not null references public.subjects(id),
 group_code text not null, jp integer not null check(jp>0), created_at timestamptz not null default now(),
 unique(scenario_id,group_code)
);

create or replace function public.is_admin()
returns boolean language sql stable security definer set search_path=public
as $$ select exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='administrator') $$;

create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path=public
as $$
declare proposed text;
begin
 proposed := coalesce(nullif(trim(new.raw_user_meta_data->>'username'),''),split_part(new.email,'@',1));
 insert into public.profiles(id,username,email,role) values(new.id,proposed,new.email,'guest')
 on conflict(id) do nothing;
 return new;
end $$;
drop trigger if exists on_auth_user_created_teachopt on auth.users;
create trigger on_auth_user_created_teachopt after insert on auth.users
for each row execute function public.handle_new_user();

create or replace function public.touch_updated_at()
returns trigger language plpgsql as $$ begin new.updated_at=now(); return new; end $$;
drop trigger if exists teachers_touch on public.teachers;
create trigger teachers_touch before update on public.teachers for each row execute function public.touch_updated_at();

create or replace function public.check_assignment_subject()
returns trigger language plpgsql as $$
declare c text; begin select category into c from public.subjects where id=new.subject_id;
if c is null or c<>new.assignment_type then raise exception 'Kategori mapel tidak sesuai dengan jenis penugasan'; end if;
return new; end $$;
drop trigger if exists assignment_subject_guard on public.teaching_assignments;
create trigger assignment_subject_guard before insert or update on public.teaching_assignments for each row execute function public.check_assignment_subject();

create or replace function public.check_simulation_subject()
returns trigger language plpgsql as $$
declare c text; begin select category into c from public.subjects where id=new.subject_id;
if c is distinct from 'elective' then raise exception 'Simulasi XI hanya untuk mapel pilihan'; end if;
return new; end $$;
drop trigger if exists simulation_subject_guard on public.simulation_demands;
create trigger simulation_subject_guard before insert or update on public.simulation_demands for each row execute function public.check_simulation_subject();

create or replace view public.v_teacher_actual_workload as
select t.id teacher_id,t.name,t.nip,coalesce(sum(a.jp),0)::int actual_jp
from public.teachers t left join public.teaching_assignments a on a.teacher_id=t.id group by t.id,t.name,t.nip;
create or replace view public.v_simulation_group_demand as
select d.scenario_id,d.subject_id,s.name subject_name,d.student_count,
case when d.student_count=0 then 0 else ceil(d.student_count/36.0)::int end group_count,
(case when d.student_count=0 then 0 else ceil(d.student_count/36.0)::int end*5)::int required_jp
from public.simulation_demands d join public.subjects s on s.id=d.subject_id;

-- Enable RLS
alter table public.profiles enable row level security;
alter table public.teachers enable row level security;
alter table public.subjects enable row level security;
alter table public.teacher_competencies enable row level security;
alter table public.teaching_assignments enable row level security;
alter table public.simulation_scenarios enable row level security;
alter table public.simulation_demands enable row level security;
alter table public.simulation_allocations enable row level security;

-- Remove older broad policies if upgrading from v1
do $$ declare x record; begin
 for x in select schemaname,tablename,policyname from pg_policies where schemaname='public'
 loop execute format('drop policy if exists %I on %I.%I',x.policyname,x.schemaname,x.tablename); end loop;
end $$;

create policy profiles_read_self_or_admin on public.profiles for select to authenticated
using(id=auth.uid() or public.is_admin());
create policy profiles_update_admin on public.profiles for update to authenticated
using(public.is_admin()) with check(public.is_admin());

-- All authenticated users can read core reference data.
create policy teachers_read on public.teachers for select to authenticated using(true);
create policy subjects_read on public.subjects for select to authenticated using(true);
create policy competencies_read on public.teacher_competencies for select to authenticated using(true);
create policy assignments_read on public.teaching_assignments for select to authenticated using(true);

-- Only Administrator can write master/actual data.
create policy teachers_admin_write on public.teachers for all to authenticated using(public.is_admin()) with check(public.is_admin());
create policy subjects_admin_write on public.subjects for all to authenticated using(public.is_admin()) with check(public.is_admin());
create policy competencies_admin_write on public.teacher_competencies for all to authenticated using(public.is_admin()) with check(public.is_admin());
create policy assignments_admin_write on public.teaching_assignments for all to authenticated using(public.is_admin()) with check(public.is_admin());

-- Guests and administrators may create and maintain their own planning scenarios.
create policy scenarios_read on public.simulation_scenarios for select to authenticated using(true);
create policy scenarios_insert on public.simulation_scenarios for insert to authenticated with check(true);
create policy scenarios_update on public.simulation_scenarios for update to authenticated using(true) with check(true);
create policy scenarios_delete on public.simulation_scenarios for delete to authenticated using(true);
create policy demands_read on public.simulation_demands for select to authenticated using(true);
create policy demands_insert on public.simulation_demands for insert to authenticated with check(true);
create policy demands_update on public.simulation_demands for update to authenticated using(true) with check(true);
create policy demands_delete on public.simulation_demands for delete to authenticated using(true);
create policy allocations_read on public.simulation_allocations for select to authenticated using(true);
create policy allocations_admin_write on public.simulation_allocations for all to authenticated using(public.is_admin()) with check(public.is_admin());

grant usage on schema public to authenticated;
grant select on public.profiles to authenticated;
grant update(username) on public.profiles to authenticated;
grant select,insert,update,delete on public.teachers,public.subjects,public.teacher_competencies,public.teaching_assignments,public.simulation_scenarios,public.simulation_demands,public.simulation_allocations to authenticated;
grant select on public.v_teacher_actual_workload,public.v_simulation_group_demand to authenticated;

-- FIRST ADMINISTRATOR BOOTSTRAP:
-- 1) Register first account through TEACH-OPT.
-- 2) Run manually in SQL Editor, replacing email:
-- update public.profiles p set role='administrator'
-- from auth.users u where p.id=u.id and u.email='bk@sekolah.sch.id';
-- Only trusted project owner should execute this promotion.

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
