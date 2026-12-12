# IronLog — Gym Progress Tracker (Multi-User)

Aplikasi web mobile-friendly (responsive) untuk mencatat progres latihan gym multi-user menggunakan **Python (Flask)**, **SQLite** (`gym_tracker.db` secara default), dan **HTML / Tailwind CSS / JavaScript / Chart.js**.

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

## Konfigurasi `.env` (Default SQLite)

```env
DATABASE_PATH=gym_tracker.db
SECRET_KEY=dev-secret-key-change-in-production
FLASK_DEBUG=0
PORT=5000
```

Saat aplikasi pertama kali dijalankan, `db.init_db()` otomatis membuat file database `gym_tracker.db` di folder proyek dan 4 tabel (`users`, `workouts`, `exercises`, `sets`) jika belum tersedia.

## Menjalankan Secara Lokal

1. Pasang dependensi:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Jalankan aplikasi:
   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```
3. Buka di browser: `http://localhost:5000` (atau lewat HP di jaringan Wi-Fi yang sama menggunakan IP lokal komputer pada port `5000`).

## Pengujian Otomatis

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Deployment ke PythonAnywhere (Gratis) & Cloud Hosting

1. Clone repositori di console PythonAnywhere:
   ```bash
   git clone https://github.com/JorgisAlkindi/ironlog-gym.git
   cd ironlog-gym
   ```
2. Buat virtualenv dan pasang dependensi:
   ```bash
   mkvirtualenv ironlog-env --python=/usr/bin/python3.10
   pip install -r requirements.txt
   ```
3. Buat file `.env` (salin dari `.env.example`) dan isi `SECRET_KEY` acak yang panjang.
4. Pada tab **Web** di PythonAnywhere, atur **Source code** dan **Working directory** ke folder proyek, lalu pada file **WSGI configuration** arahkan ke `wsgi.py`:
   ```python
   import sys
   path = '/home/USERNAME/ironlog-gym'
   if path not in sys.path:
       sys.path.insert(0, path)

   from wsgi import application
   ```
5. Untuk hosting cloud lain (Render, Railway, VPS), jalankan:
   ```bash
   gunicorn wsgi:application --bind 0.0.0.0:$PORT
   ```
   atau `python app.py` (berjalan di `host='0.0.0.0'`).
