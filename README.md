# IronLog — Gym Progress Tracker (Multi-User)

Aplikasi web mobile-friendly (responsive) untuk mencatat progres latihan gym multi-user menggunakan **Python (Flask)**, **MySQL**, dan **HTML / Tailwind CSS / JavaScript / Chart.js**.

## Fitur Utama

1. **Sistem Autentikasi Multi-User (`Flask-Login` & Password Hashing)**
   - Registrasi, login, logout, dan proteksi seluruh rute privat.
   - Setiap data (`workouts`, `exercises`, `sets`) terikat pada `user_id` masing-masing sehingga data antar pengguna terisolasi.
2. **Dashboard Pribadi**
   - Ringkasan sesi latihan terakhir, total volume, total sesi, dan daftar PR teratas.
   - Grafik **Progressive Overload** interaktif menggunakan Chart.js (Beban Maksimal, Estimasi 1RM, dan Total Volume per gerakan).
3. **Manajemen Program Latihan**
   - Buat, edit, dan hapus template split latihan sendiri (seperti *Push, Pull, Legs*) serta opsi memuat template PPL bawaan.
4. **Sesi Latihan Aktif & Rest Timer**
   - Mulai latihan dari template split atau latihan bebas, catat set, repetisi, dan beban (`kg`) dengan tombol cepat +/-.
   - Dilengkapi **Rest Timer** antar set (preset `60d`, `90d`, `120d`, `180d`, `+15d`, auto-start, notifikasi suara & getar).
5. **Riwayat & Rekor Pribadi (PR)**
   - Filter riwayat latihan berdasarkan tanggal dan deteksi otomatis Personal Record (PR) tertinggi per gerakan milik pengguna.

## Konfigurasi `.env` (Default XAMPP)

```env
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=
DB_PORT=3306
DB_NAME=gym_tracker
SECRET_KEY=dev-secret-key-change-in-production
FLASK_DEBUG=0
PORT=5000
```

Saat aplikasi pertama kali dijalankan, `db.init_db()` otomatis membuat database `gym_tracker` dan 4 tabel (`users`, `workouts`, `exercises`, `sets`) jika belum tersedia.

## Menjalankan Secara Lokal

1. Pastikan MySQL (mis. dari XAMPP) sudah berjalan di port `3306`.
2. Aktifkan virtual environment dan pasang dependensi:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Jalankan aplikasi:
   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```
4. Buka di browser: `http://localhost:5000` (atau lewat HP di jaringan Wi-Fi yang sama menggunakan IP lokal komputer pada port `5000`).

## Pengujian Otomatis

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Deployment ke Cloud Hosting

- Aplikasi berjalan di `host='0.0.0.0'` dan membaca port dari environment variable `PORT` (default `5000`).
- Untuk server Linux/cloud (Railway, Render, VPS, dll.), gunakan `gunicorn` dari `requirements.txt`:
  ```bash
  gunicorn app:create_app() --bind 0.0.0.0:$PORT
  ```
  (atau jalankan `python app.py` langsung).
- Pastikan seluruh variabel `.env` (`DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_PORT`, `DB_NAME`, `SECRET_KEY`) diisi pada konfigurasi environment cloud Anda.
