# TEACH-OPT — Paket aplikasi

Paket ini memisahkan tiga layanan:

1. **GitHub + Vercel** — menyimpan dan menerbitkan frontend (`index.html`, aset, dan `config.js`).
2. **Supabase** — database PostgreSQL, autentikasi email/password, Row Level Security, dan Edge Function untuk pembuatan akun oleh Administrator.
3. **Optimizer API (opsional)** — layanan Python FastAPI + Google OR-Tools di folder `optimizer/`. Ini perlu deployment terpisah jika ingin memakai solver CP-SAT.

## A. File yang diunggah ke GitHub

Unggah **seluruh isi folder `TEACH-OPT-Release`** ke root repository GitHub, kecuali `config.js` lokal yang berisi konfigurasi project. Unggah `config.js` yang hanya berisi Project URL dan anon/public key. Jangan unggah password, `.env`, atau `service_role` key.

File penting:

- `index.html` — aplikasi frontend.
- `assets/` — gambar dan aset antarmuka.
- `config.example.js` — contoh konfigurasi; salin menjadi `config.js` di komputer lokal.
- `vercel.json` — konfigurasi deployment Vercel.
- `supabase/schema.sql` — skema database dan kebijakan akses; dijalankan di Supabase, bukan diunggah sebagai pengganti frontend.
- `supabase/functions/admin-create-user/index.ts` — Edge Function; di-deploy ke Supabase CLI, bukan dijalankan oleh Vercel.
- `optimizer/` — layanan optimasi terpisah (opsional).
- `templates/` — template impor Excel.

## B. Setup Supabase

1. Buat project baru di Supabase.
2. Buka **SQL Editor → New query**.
3. Buka file `supabase/schema.sql`, salin seluruh isinya, tempel ke SQL Editor, lalu tekan **Run**.
4. Buka **Project Settings → API**. Salin `Project URL` dan `anon/public key`.
5. Jangan pernah menyalin `service_role` key ke frontend, GitHub, `config.js`, atau Vercel frontend environment.

## C. Konfigurasi frontend

1. Salin `config.example.js` menjadi file bernama `config.js`.
2. Isi nilai `url` dengan Project URL Supabase dan `anonKey` dengan anon/public key.
3. Jika optimizer belum di-deploy, kosongkan `optimizerUrl` menjadi string kosong: `optimizerUrl: ""`.
4. Simpan `config.js` di root folder agar berada sejajar dengan `index.html`.
5. `config.js` boleh diunggah ke GitHub karena Project URL dan anon/public key adalah konfigurasi frontend yang memang terlihat oleh browser. Jangan pernah memasukkan password atau `service_role` key ke file ini.

Catatan: anon/public key memang digunakan oleh browser. Keamanan akses data harus ditegakkan oleh RLS di Supabase.

## D. Buat akun Administrator pertama

Aplikasi saat ini login memakai **email + password**. Username disimpan sebagai nama akun, belum dapat digunakan untuk login.

1. Buka website setelah deployment.
2. Pada halaman login, masukkan email yang akan menjadi akun Guru BK Administrator dan password yang dipilih, lalu gunakan tombol **Daftar akun**.
3. Selesaikan verifikasi email jika Supabase mewajibkannya.
4. Di Supabase, buka **SQL Editor → New query**.
5. Jalankan SQL berikut. Ganti email dan username dengan nilai yang benar-benar dipakai saat registrasi:

```sql
UPDATE public.profiles AS p
SET username = 'admin_bk',
    email = u.email,
    role = 'administrator'
FROM auth.users AS u
WHERE p.id = u.id
  AND lower(u.email) = lower('EMAIL_ADMIN_YANG_DIPAKAI');
```

6. Pastikan tepat satu baris diperbarui. Jika nol baris, periksa apakah email sudah terdaftar dan apakah trigger `profiles` berhasil membuat profil.
7. Logout dari aplikasi, lalu login kembali. Akun tersebut seharusnya tampil sebagai Administrator.

**Jangan menaruh password di SQL.** Password disimpan dan diverifikasi oleh Supabase Auth. Jangan membagikan password awal; ganti setelah aktivasi bila password pernah dibagikan melalui chat.

## E. Deploy Edge Function untuk membuat akun berikutnya

Fungsi ini dipakai oleh menu Manajemen Akun. Jalankan dari komputer yang sudah memasang Supabase CLI dan sudah login ke akun Supabase:

```bash
supabase login
supabase link --project-ref PROJECT_REF_ANDA
supabase secrets set SUPABASE_URL="https://PROJECT_REF_ANDA.supabase.co" SUPABASE_ANON_KEY="ANON_PUBLIC_KEY_ANDA" SUPABASE_SERVICE_ROLE_KEY="SERVICE_ROLE_KEY_ANDA"
supabase functions deploy admin-create-user
```

Ambil `PROJECT_REF`, anon key, dan service role key dari dashboard Supabase. `SERVICE_ROLE_KEY` hanya disimpan sebagai secret Supabase Edge Function. Jangan masukkan ke GitHub atau frontend.

## F. Upload ke GitHub dan deploy ke Vercel

1. Buat repository GitHub baru, misalnya `teach-opt`.
2. Upload seluruh isi folder aplikasi ke **root repository**. Pastikan `index.html`, `vercel.json`, `assets/`, `supabase/`, `optimizer/`, dan `templates/` terlihat di root.
3. Pastikan `config.js` juga ikut diunggah ke root repository. File ini hanya boleh berisi Project URL dan anon/public key, bukan password atau service role key.
4. Di Vercel pilih **Add New → Project**, import repository GitHub tersebut.
5. Framework Preset: **Other**. Build Command: kosongkan. Output Directory: `.` (root). Deploy.
6. Setelah deployment, buka domain Vercel dan uji registrasi/login serta koneksi database.

## G. Optimizer API (opsional)

Folder `optimizer/` adalah backend terpisah. Deploy sebagai Python web service di penyedia yang mendukung Docker/Python (misalnya Render). Gunakan `optimizer/README.md` sebagai panduan. Setelah aktif, masukkan URL API ke `optimizerUrl` dalam `config.js`. Sebelum produksi, batasi CORS ke domain Vercel dan tambahkan autentikasi untuk endpoint optimizer.

## H. Pemeriksaan sebelum digunakan

- Pastikan email Administrator benar dan akun dapat login.
- Pastikan role akun Administrator benar di `public.profiles`.
- Uji akun Guest dan pastikan tidak bisa mengubah data master/aktual.
- Uji impor dengan salinan data terlebih dahulu.
- Periksa kebijakan RLS dan pembatasan akses skenario simulasi sebelum memuat data sekolah sungguhan.
- Paket ini adalah baseline implementasi; lakukan pengujian end-to-end pada project Supabase dan domain Vercel milik sekolah sebelum dipakai operasional.
