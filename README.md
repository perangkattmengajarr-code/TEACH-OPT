# TEACH-OPT Release v4 — Vercel Full Stack

TEACH-OPT v4 menggunakan satu project Vercel untuk frontend statis dan backend Python FastAPI. Supabase tetap menjadi database PostgreSQL, autentikasi, Row Level Security, dan Edge Function manajemen akun. Tidak ada ketergantungan pada Render.

## 1. Struktur project

```text
TEACH-OPT-Release/
├── app.py                         # FastAPI entrypoint Vercel
├── requirements.txt               # Python dependencies
├── .python-version                # Python 3.12
├── vercel.json                    # Function configuration
├── public/
│   ├── index.html                 # Frontend
│   ├── config.js                  # Supabase public config (edit sebelum deploy)
│   ├── config.example.js          # Contoh konfigurasi
│   └── assets/
├── optimizer/
│   ├── __init__.py
│   └── solver.py                  # OR-Tools CP-SAT model
├── supabase/
│   ├── schema.sql
│   └── functions/admin-create-user/index.ts
└── templates/
    └── TEACH-OPT_Import_Template.xlsx
```

## 2. Persyaratan dan catatan runtime

- Vercel Python Runtime mendukung FastAPI dan dependency dari `requirements.txt`.
- Python ditetapkan ke 3.12.
- OR-Tools dipasang sebagai binary wheel melalui PyPI.
- Vercel FastAPI app dijalankan sebagai satu Function. `app.py` adalah entrypoint.
- Berkas frontend ditempatkan di `public/`, sesuai mekanisme static assets Vercel.
- Fungsi optimizer dibatasi 60 detik dan CP-SAT memiliki time limit 10 detik.
- Bundle Python standar Vercel memiliki batas 500 MB. Large Functions hingga 5 GB merupakan beta dan memerlukan Fluid Compute. Periksa ukuran hasil build pada deployment.
- `SUPABASE_URL` dan `SUPABASE_ANON_KEY` juga diatur sebagai Environment Variables Vercel untuk validasi access token di backend. Jangan menambahkan service-role key ke Vercel frontend atau GitHub.

## 3. Setup Supabase

1. Buat project di https://supabase.com/dashboard.
2. Buka SQL Editor → New query.
3. Jalankan seluruh `supabase/schema.sql`.
4. Buka Project Settings → API.
5. Catat Project URL dan publishable key/anon public key.
6. Jangan menaruh `service_role` key di `public/config.js`.

### Konfigurasi frontend

Edit `public/config.js`:

```javascript
window.TEACH_OPT_CONFIG = {
  url: "https://PROJECT-REF.supabase.co",
  anonKey: "SUPABASE_PUBLISHABLE_OR_ANON_KEY",
  optimizerUrl: "/api"
};
```

Project URL dan publishable/anon key adalah konfigurasi publik untuk browser. Keamanan data harus ditegakkan oleh RLS.

## 4. Buat repository GitHub

1. Buat repository baru, misalnya `teach-opt`.
2. Upload seluruh isi folder `TEACH-OPT-Release` ke root repository.
3. Pastikan `app.py`, `requirements.txt`, `vercel.json`, `public/`, `optimizer/`, dan `supabase/` berada di root.
4. `public/config.js` boleh diunggah hanya setelah diisi Project URL dan publishable/anon key. Jangan pernah mengunggah password, `.env`, atau service-role key.

## 5. Deploy ke Vercel

1. Buka https://vercel.com/new.
2. Import repository GitHub `teach-opt`.
3. Framework Preset: Other (atau preset FastAPI jika terdeteksi otomatis).
4. Root Directory: `./`.
5. Biarkan Build Command dan Output Directory kosong; jangan set Output Directory ke `public`, karena `public/` adalah direktori static assets yang dikelola Vercel.
6. Tambahkan Environment Variables berikut:
   - `SUPABASE_URL` = Project URL Supabase
   - `SUPABASE_ANON_KEY` = publishable/anon public key Supabase
7. Pilih environment Production, Preview, dan Development sesuai kebutuhan.
8. Klik Deploy.

Jika Vercel menampilkan pesan bundle Python melebihi batas standar, periksa ukuran dan log build. Jangan mengaktifkan Large Functions sebelum memahami status beta, dukungan paket, dan ketentuan plan akun.

## 6. Uji backend

Setelah deploy, buka:

- `https://DOMAIN-VERCEL/api/health`

Hasil yang diharapkan:

```json
{
  "status": "ok",
  "application": "TEACH-OPT",
  "engine": "OR-Tools CP-SAT"
}
```

Endpoint `/api/optimize` hanya menerima POST dan memerlukan Supabase access token yang valid. Frontend mengambil token aktif dari Supabase Auth dan mengirimkannya sebagai Bearer token.

## 7. Deploy Supabase Edge Function

Pasang Supabase CLI, lalu dari root project jalankan:

```bash
supabase login
supabase link --project-ref PROJECT_REF_ANDA
supabase secrets set SUPABASE_URL="https://PROJECT-REF.supabase.co" SUPABASE_ANON_KEY="SUPABASE_ANON_KEY" SUPABASE_SERVICE_ROLE_KEY="SERVICE_ROLE_KEY"
supabase functions deploy admin-create-user
```

`SERVICE_ROLE_KEY` hanya menjadi secret Supabase Edge Function. Jangan menyimpannya di source code atau GitHub. Sebelum produksi, batasi CORS Edge Function ke domain Vercel yang sebenarnya.

## 8. Aktivasi Administrator pertama

1. Daftarkan akun melalui halaman aplikasi menggunakan email dan password.
2. Selesaikan verifikasi email jika diaktifkan.
3. Di Supabase SQL Editor jalankan (ganti email dan username):

```sql
UPDATE public.profiles AS p
SET username = 'admin_bk',
    email = u.email,
    role = 'administrator'
FROM auth.users AS u
WHERE p.id = u.id
  AND lower(u.email) = lower('EMAIL_ADMIN_YANG_DIPAKAI');
```

4. Pastikan tepat satu baris diperbarui.
5. Logout dan login kembali.

Login pada versi ini tetap menggunakan email + password. Username ditampilkan sebagai identitas akun, bukan credential login.

## 9. Aturan optimasi yang diterapkan

- Data aktual menjadi baseline terkunci; optimizer hanya menambah alokasi simulasi yang dikirim sebagai input.
- Kelompok simulasi dialokasikan hanya kepada guru yang memiliki kompetensi mata pelajaran terkait.
- Hard cap 36 JP diterapkan pada total JP aktual + alokasi simulasi baru untuk guru yang baseline aktualnya tidak melebihi 36 JP.
- Jika beban aktual seorang guru sudah di atas 36 JP, baseline aktual dipertahankan dan guru tersebut tidak menerima kelompok baru.
- Kelompok tidak teralokasi dikembalikan sebagai `unallocated_groups`; sistem tidak menciptakan kelompok untuk mengejar 24 JP.
- Objective memprioritaskan pengurangan kelompok tidak teralokasi, kemudian mengurangi kekurangan menuju 24 JP.
- Kebutuhan kelompok XI tetap dihitung frontend dari `ceil(student_count / 36)` dengan 5 JP per kelompok.

## 10. Pemeriksaan sebelum operasional

- Uji `/api/health` dan periksa Vercel Runtime Logs.
- Uji login dan RLS dengan akun Administrator serta Guest.
- Uji endpoint optimasi dengan access token yang valid dan tanpa token (harus 401).
- Uji data aktual dan pastikan simulasi tidak mengubahnya.
- Uji kasus guru baseline 34 JP dengan satu kelompok 5 JP (kelompok tidak boleh diberikan kepada guru tersebut).
- Uji kasus baseline aktual di atas 36 JP (baseline tetap dilaporkan, tidak diberi tambahan).
- Audit RLS `scenarios` dan `simulation_demands`: pada skema awal kebijakan simulasi mengizinkan authenticated users mengubah skenario secara luas; batasi berdasarkan owner sebelum memuat data operasional.
- Uji import Excel, duplikasi, validasi NIP/kode mapel, dan rollback.
- Periksa ukuran Python Function dan cold start OR-Tools.

Paket ini merupakan baseline migrasi dan belum diuji pada akun Vercel/Supabase milik sekolah. Lakukan deployment Preview dan pengujian dengan data dummy sebelum produksi.


## Release v5 — Premium Dashboard UI
- Refresh sidebar with integrated abstract topographic contour background.
- Replace text-symbol navigation with Lucide icons and grouped navigation labels.
- Rework dashboard hierarchy, chart panels, workflow panel, and system parameter cards.
- Preserve the existing Supabase, FastAPI/OR-Tools, authentication, CRUD, import/export, and business-logic implementation from v4.
- No database schema or workload business-rule changes in this UI refresh.
