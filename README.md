# 👟 Sports Station — Sistem Informasi Penjualan & Manajemen Persediaan Lintas Gerai (*Ship-from-Store*)

Dokumentasi teknis dan akademis lengkap mengenai perancangan basis data relasional (3NF/BCNF), arsitektur modular aplikasi web *full-stack*, penegakan aturan bisnis, keamanan transaksi, serta panduan instalasi dan pengujian sistem **Sports Station Omnichannel Retail**.

---

## 📋 Daftar Isi

1. [Gambaran Umum Sistem & Fitur Utama](#-1-gambaran-umum-sistem--fitur-utama)
2. [Tumpukan Teknologi (*Tech Stack*)](#-2-tumpukan-teknologi-tech-stack)
3. [Arsitektur Modular & Struktur Direktori Proyek](#-3-arsitektur-modular--struktur-direktori-proyek)
4. [Arsitektur Basis Data (9 Tabel — 3NF / BCNF)](#-4-arsitektur-basis-data-9-tabel--3nf--bcnf)
5. [Penegakan Aturan Bisnis (R1–R11) & Matriks Otorisasi](#-5-penegakan-aturan-bisnis-r1r11--matriks-otorisasi)
6. [Keamanan Aplikasi & Konkurensi Transaksi](#-6-keamanan-aplikasi--konkurensi-transaksi)
7. [Spesifikasi Lengkap 41 Rute Aplikasi](#-7-spesifikasi-lengkap-41-rute-aplikasi)
8. [Kueri SQL, Laporan Analitis (Q1–Q8), & Uji Integritas (C1–C11)](#-8-kueri-sql-laporan-analitis-q1q8--uji-integritas-c1c11)
9. [Panduan Instalasi, Konfigurasi, & Menjalankan Aplikasi](#-9-panduan-instalasi-konfigurasi--menjalankan-aplikasi)
10. [Verifikasi Otomatis Sistem (`verify_system.py`)](#-10-verifikasi-otomatis-sistem-verify_systempy)

---

## 🎯 1. Gambaran Umum Sistem & Fitur Utama

**Sports Station** adalah aplikasi web *omnichannel retail* berbasis konsep **Ship-from-Store**, yang menghubungkan pelanggan daring langsung dengan saldo persediaan fisik di berbagai cabang gerai kota secara *real-time*. Sistem dibagi ke dalam dua portal utama dengan pemisahan hak akses (*Role-Based Access Control*):

### A. Portal Pelanggan (*Customer & Public Storefront*)
* **Katalog & Pencarian Produk:** Penelusuran produk olahraga dengan filter berdasarkan merek (`BRAND`), kategori olahraga (`CATEGORY`), dan kata kunci nama produk.
* **Transparansi Stok Lintas Gerai:** Pada halaman detail produk, pelanggan dapat memantau ketersediaan ukuran (EU) beserta status stok di setiap gerai (*Aman* $> 3$, *Menipis* $1\text{--}3$, *Habis* $= 0$).
* **Pembaruan Harga & Diskon *Real-Time*:** Katalog dan detail produk menyinkronkan harga efektif serta status diskon berjangka secara otomatis setiap 4 detik tanpa muat ulang halaman melalui endpoint `GET /api/prices` (`live-price.js`).
* **Keranjang & *Checkout Ship-from-Store*:** Sistem memvalidasi ketersediaan stok seluruh item di keranjang terhadap setiap cabang gerai dan menonaktifkan pilihan gerai yang stoknya tidak mencukupi. Saat *checkout*, harga efektif saat itu dibekukan ke dalam detail nota (`ChargedPrice`).
* **Manajemen Profil & Pembatalan Mandiri:** Pelanggan dapat mendaftar langsung (tanpa syarat transaksi awal), memperbarui alamat pengiriman kapan saja, serta membatalkan pesanan berstatus `Processing` dengan wajib menyertakan alasan; saldo stok gerai otomatis dipulihkan secara atomik.

### B. Portal Internal (*Owner / Admin Toko*)
* **Autentikasi Terpusat Berbasis `.env`:** Kredensial tunggal Owner dikonfigurasi sepenuhnya melalui variabel lingkungan `.env` menggunakan hash `scrypt` tanpa *hardcode* di kode sumber.
* **Dashboard Operasional & Inbox Reset Sandi:** Menampilkan ringkasan KPI (omzet pesanan valid, total pesanan, antrean `Processing`, jumlah stok kritis), pantauan stok menipis, serta kotak masuk (*inbox*) persetujuan atau penolakan permohonan reset kata sandi pelanggan.
* **Koordinasi Stok Lintas Cabang:** Matriks manajemen persediaan per gerai dan varian SKU untuk memperbarui saldo fisik maupun mengalokasikan stok baru (`ON DUPLICATE KEY UPDATE`).
* **Kontrol Alur Pengiriman & Pembatalan:** Mengelola siklus hidup pesanan (`Processing` $\rightarrow$ `Shipped` $\rightarrow$ `Delivered`) atau membatalkan pesanan (`Cancelled` dengan alasan wajib) disertai pemulihan stok otomatis.
* **Master Data & Diskon Berjangka:** Pengelolaan produk, varian ukuran (SKU), perubahan harga dasar, penjadwalan diskon berjangka (`DiscountStart` – `DiscountEnd`), serta demonstrasi perlindungan `ON DELETE RESTRICT`.
* **Laporan Analitis & Uji Integritas DBMS:** Antarmuka web interaktif untuk menjalankan 8 kueri analitis (`Q1`–`Q8`) dan 11 skenario pengujian pelanggaran *constraint* database (`C1`–`C11`).

---

## 🛠️ 2. Tumpukan Teknologi (*Tech Stack*)

| Lapisan | Teknologi & Pustaka | Peran dalam Sistem |
| :--- | :--- | :--- |
| **Frontend** | HTML5 (Jinja2 *Server-Side Rendering*), CSS3 Modular (`tokens.css`, `components.css`, `style.css`, `admin.css`), Vanilla JavaScript (`live-price.js`, `ui.js`) | Antarmuka responsif *Sporty Modern Clean* berbasis *design tokens*, pembaruan harga *live* setiap 4 detik, dan interaksi modal/notifikasi tanpa ketergantungan framework eksternal. |
| **Backend** | Python 3.10+, **Flask** (`>= 3.0.0`), Werkzeug Security, Jinja2, `python-dotenv` | Arsitektur berlapis (*Routes*, *Services*, *Queries*), proteksi CSRF pada seluruh permintaan `POST`, *hashing* sandi `scrypt`, serta manajemen sesi berbasis peran. |
| **Basis Data** | **MySQL 8.0.16+**, `PyMySQL` (`>= 1.1.0`), `cryptography` | Mesin relasional InnoDB dengan 9 tabel ternormalisasi (3NF/BCNF), `CHECK` *constraints*, *trigger* sinkronisasi total nota, serta transaksi manual dengan *row-level locking* (`FOR UPDATE` / `FOR SHARE`). |

---

## 📂 3. Arsitektur Modular & Struktur Direktori Proyek

Kode sumber diorganisasi secara modular dengan memisahkan tanggung jawab antara lapisan presentasi (`frontend/`), titik masuk aplikasi (`app.py`, `sport.py`), konfigurasi & koneksi database (`config.py`, `db.py`), lapisan layanan (`services/`), lapisan kueri & pengujian (`queries/`), serta definisi rute (`routes/`):

```text
Basis Data Sports Station/
├── README.md                                # Dokumentasi utama proyek (berkas ini)
├── .gitignore                               # Pengecualian berkas sensitif & environment
│
├── backend/                                 # Seluruh logika server-side & basis data
│   ├── sport.py                             # Launcher utama aplikasi web (port 5000)
│   ├── app.py                               # Inisialisasi Flask, CSRF hook, context processor, & registrasi rute
│   ├── config.py                            # Pembacaan & validasi konfigurasi wajib dari .env
│   ├── db.py                                # Koneksi PyMySQL (DictCursor) & context manager transaction()
│   ├── requirements.txt                     # Daftar dependensi Python (Flask, PyMySQL, dll.)
│   ├── .env                                 # Konfigurasi environment aktif (DB, SECRET_KEY, akun Owner)
│   ├── .env.example                         # Templat contoh konfigurasi environment
│   ├── make_owner_hash.py                   # Utilitas CLI pembuat hash kata sandi scrypt untuk Owner
│   ├── verify_system.py                     # Skrip pengujian end-to-end otomatis (R1-R11 & C1-C11)
│   ├── reset_inbox.json                     # Penyimpanan log lokal permohonan reset sandi pelanggan
│   ├── hasil_pengujian.md                   # Laporan dokumentasi hasil pengujian sistem
│   │
│   ├── routes/                              # Lapisan Kontroler HTTP (41 Rute Aplikasi)
│   │   ├── __init__.py                      # Agregasi registrasi seluruh rute ke instance Flask
│   │   ├── auth.py                          # 7 rute autentikasi, registrasi pelanggan, & pengajuan reset sandi
│   │   ├── customer.py                      # 11 rute katalog, API harga JSON, keranjang, checkout, profil, & pesanan
│   │   └── admin.py                         # 23 rute dashboard, inbox, stok, pesanan, master data, laporan, & uji DB
│   │
│   ├── services/                            # Lapisan Logika Bisnis & Utilitas Bersama
│   │   ├── __init__.py
│   │   ├── pricing.py                       # Ekspresi SQL harga efektif & validasi periode diskon aktif
│   │   ├── security.py                      # Generator/validator token CSRF & decorator RBAC login_required
│   │   └── helpers.py                       # Pemformat mata uang Rupiah, pencari aset gambar, & I/O inbox JSON
│   │
│   ├── queries/                             # Lapisan Kueri Analitis & Pengujian Integritas
│   │   ├── __init__.py
│   │   ├── analytical_queries.py            # Implementasi 8 kueri analitis (Q1 - Q8) untuk laporan Owner
│   │   └── constraint_tests.py              # Definisi & eksekutor 11 uji pelanggaran constraint (C1 - C11)
│   │
│   └── database/                            # Skrip DDL, DML, & Dokumentasi Basis Data
│       ├── project_sportstation_DB.sql      # DDL 9 tabel (3NF/BCNF), constraint, trigger, index, & data awal
│       ├── Querry.sql                       # Kumpulan kueri CRUD (A1-A6), Analitis (Q1-Q8), Uji (C1-C11), Diskon (D1-D4)
│       └── README.md                        # Dokumentasi detail skema tabel & relasi basis data
│
├── frontend/                                # Lapisan Antarmuka Pengguna (Jinja2 + CSS + Vanilla JS)
│   ├── static/
│   │   ├── css/
│   │   │   ├── tokens.css                   # Design System: variabel warna, tipografi, spasi, & elevasi
│   │   │   ├── components.css               # Komponen UI reusable: tombol, kartu, badge, tabel, modal, alert
│   │   │   ├── style.css                    # Layout utama storefront: navbar responsif, katalog, detail, keranjang
│   │   │   └── admin.css                    # Tata letak khusus Portal Owner: kartu KPI, matriks stok, panel uji
│   │   ├── js/
│   │   │   ├── live-price.js                # Polling berkala GET /api/prices tiap 4 detik
│   │   │   └── ui.js                        # Interaksi UI: menu mobile, penutup alert, modal, & proteksi double-submit
│   │   └── images/
│   │       └── products/                    # Aset foto produk katalog (.jpeg)
│   └── templates/
│       ├── base.html                        # Kerangka induk HTML (font, CSS, CSRF, layout utama)
│       ├── auth.html                        # Halaman masuk, pendaftaran pelanggan, lupa sandi, & login Owner
│       ├── partials/                        # Komponen template modular
│       │   ├── navbar.html                  # Navigasi adaptif berdasarkan peran (Publik, Pelanggan, Owner)
│       │   ├── flash_messages.html          # Tampilan pesan notifikasi Flask dengan ikon & tombol tutup
│       │   └── footer.html                  # Footer informasi sistem
│       ├── customer/                        # Templat Portal Pelanggan
│       │   ├── catalog.html                 # Katalog produk, pencarian, & filter merek/kategori
│       │   ├── product_detail.html          # Detail produk, pilihan ukuran EU, & ketersediaan stok per cabang
│       │   ├── cart.html                    # Keranjang sesi & pemilih gerai pemenuhan (Ship-from-Store)
│       │   ├── profile.html                 # Pengaturan profil & alamat pengiriman pelanggan
│       │   └── orders.html                  # Riwayat transaksi pelanggan & modal pembatalan pesanan
│       └── admin/                           # Templat Portal Owner
│           ├── dashboard.html               # Ringkasan KPI, pesanan terbaru, stok kritis, & inbox reset sandi
│           ├── stock.html                   # Matriks koordinasi stok lintas gerai
│           ├── orders.html                  # Manajemen status pengiriman & pembatalan pesanan
│           ├── master.html                  # Manajemen master produk, varian, diskon berjangka, & pelanggan
│           ├── reports.html                 # Penyajian hasil 8 kueri analitis (Q1 - Q8)
│           └── testing.html                 # Panel eksekusi 11 uji constraint database (C1 - C11)
│
└── docs/                                    # Dokumentasi Perancangan Akademis
    ├── RUTE_APLIKASI.md                     # Spesifikasi teknis seluruh rute & kontrak JSON /api/prices
    ├── ATURAN_BISNIS.md                     # Pemetaan detail aturan bisnis R1 - R11
    └── gambar/                              # Diagram pemodelan basis data
        ├── erd_konseptual.jpeg              # Entity Relationship Diagram Konseptual
        ├── erd_logis.jpeg                   # Model Relasional Logis
        └── diagram_fisik.jpeg               # Physical Database Diagram (MySQL)
```

---

## 🗄️ 4. Arsitektur Basis Data (9 Tabel — 3NF / BCNF)

Basis data `sports_station_db` dirancang memenuhi bentuk normal ketiga (**3NF**) dan **BCNF** menggunakan tepat **9 tabel relasional** (akun Owner tunggal dikelola pada level aplikasi melalui `.env`):

| No | Nama Tabel | Primary Key | Foreign Key & Unique Key | Deskripsi & Peran Entitas |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **`CUSTOMER`** | `CustomerID` (`VARCHAR(10)`) | `UNIQUE (Email)` | Menyimpan data profil pelanggan terdaftar dan hash kata sandi (`scrypt`). |
| 2 | **`STORE`** | `StoreID` (`VARCHAR(10)`) | — | Master gerai fisik cabang kota sebagai titik pemenuhan (*Ship-from-Store*). |
| 3 | **`BRAND`** | `BrandID` (`VARCHAR(10)`) | `UNIQUE (BrandName)` | Master merek perlengkapan olahraga (Nike, Adidas, Puma, dll.). |
| 4 | **`CATEGORY`** | `CategoryID` (`VARCHAR(10)`) | `UNIQUE (CategoryName)` | Master kategori olahraga (Running, Lifestyle, Training, Basketball, dll.). |
| 5 | **`PRODUCT`** | `ProductID` (`VARCHAR(10)`) | `FK BrandID`, `FK CategoryID` | Master produk beserta `BasePrice`, `DiscountPercent`, `DiscountStart`, dan `DiscountEnd`. |
| 6 | **`PRODUCT_VARIANT`** | `VariantID` (`VARCHAR(10)`) | `FK ProductID`, `UNIQUE (SKU)`, `UNIQUE (ProductID, Size)` | Varian ukuran (EU) dan kode SKU unik untuk setiap produk. |
| 7 | **`INVENTORY_STOCK`** | `StockID` (`INT AUTO_INCREMENT`) | `FK StoreID`, `FK VariantID`, `UNIQUE (StoreID, VariantID)` | Entitas asosiatif saldo stok fisik setiap varian produk pada masing-masing gerai. |
| 8 | **`ORDERS`** | `OrderID` (`INT AUTO_INCREMENT`, mulai `1001`) | `FK CustomerID`, `FK StoreID` | Header transaksi pesanan pelanggan beserta kanal (`Online-Web`/`Online-App`), status, dan `TotalAmount`. |
| 9 | **`ORDER_DETAIL`** | `(OrderID, LineNo)` | `FK OrderID`, `FK VariantID`, `UNIQUE (OrderID, VariantID)` | Entitas lemah rincian item pesanan yang menyimpan kuantitas dan harga beku saat *checkout* (`ChargedPrice`). |

### Mekanisme Integritas Tingkat DBMS
* **3 Trigger Sinkronisasi Otomatis (`trg_order_detail_ai`, `trg_order_detail_au`, `trg_order_detail_ad`):** Setiap operasi `INSERT`, `UPDATE`, atau `DELETE` pada `ORDER_DETAIL` secara otomatis menghitung ulang `ORDERS.TotalAmount = SUM(Quantity * ChargedPrice)`, sehingga menghilangkan anomali pembaruan pada atribut turunan.
* **`CHECK` Constraints:**
  * `chk_product_baseprice`: `BasePrice >= 0`
  * `chk_product_discount`: `DiscountPercent >= 0 AND DiscountPercent < 100`
  * `chk_product_discount_period`: Memastikan `DiscountStart` dan `DiscountEnd` wajib terisi serta `DiscountEnd > DiscountStart` apabila `DiscountPercent > 0`.
  * `chk_stock_qty`: `Quantity >= 0`
  * `chk_detail_qty`: `Quantity > 0`
  * `chk_orders_status`: `OrderStatus IN ('Processing', 'Shipped', 'Delivered', 'Cancelled')`
  * `chk_orders_cancel`: Memastikan `CancelReason` wajib diisi (tidak `NULL`/kosong) saat `OrderStatus = 'Cancelled'`, dan `NULL` saat status selain `Cancelled`.
* **Integritas Referensial (`FOREIGN KEY`):** Seluruh relasi menerapkan `ON DELETE RESTRICT` untuk melindungi rekam jejak transaksi dari penghapusan tidak sengaja, kecuali `ORDER_DETAIL.OrderID` terhadap `ORDERS.OrderID` yang menggunakan `ON DELETE CASCADE`.

---

## ⚖️ 5. Penegakan Aturan Bisnis (R1–R11) & Matriks Otorisasi

| Kode | Aturan Bisnis | Lapisan Penegak | Implementasi Teknis |
| :--- | :--- | :--- | :--- |
| **R1** | Setiap pesanan dimiliki oleh tepat satu pelanggan terdaftar | Database & Aplikasi | Kolom `ORDERS.CustomerID` bertipe `NOT NULL` dengan FK ke `CUSTOMER`; rute `POST /customer/checkout` mewajibkan sesi pelanggan aktif. |
| **R2** | Pelanggan terdaftar boleh belum memiliki riwayat pesanan | Database | Tidak ada *constraint* wajib transaksi pada `CUSTOMER` (dibuktikan melalui kueri `LEFT JOIN` pada laporan `Q2`). |
| **R3** | Setiap pesanan memuat minimal satu item rincian | Aplikasi & Transaksi | Keranjang kosong ditolak; pembuatan header `ORDERS` dan baris `ORDER_DETAIL` dieksekusi dalam satu blok `db.transaction()`. |
| **R4** | Produk atau varian boleh belum pernah dipesan | Database | Arah referensi berasal dari `ORDER_DETAIL` ke `PRODUCT_VARIANT` (dibuktikan pada laporan `Q5`). |
| **R5** | Satu varian hanya tercatat satu baris per nota/keranjang | Database & Aplikasi | `UNIQUE (OrderID, VariantID)` pada `ORDER_DETAIL`; keranjang sesi menggabungkan kuantitas varian yang sama (batas 1–99 unit). |
| **R6** | Satu ID pelanggan memiliki satu profil; alamat bebas | Database & Aplikasi | Tidak ada batasan `UNIQUE` pada `CUSTOMER.Address`; pelanggan dapat memperbarui alamat pengiriman lewat `/customer/profile`. |
| **R7** | Setiap pesanan dialokasikan ke tepat satu gerai pemenuhan | Database & Aplikasi | `ORDERS.StoreID` `NOT NULL`; halaman keranjang menonaktifkan gerai yang stoknya kurang untuk memenuhi seluruh item. |
| **R8** | Kuantitas item positif ($> 0$); stok & harga tidak negatif ($\ge 0$) | Database & Aplikasi | Ditegakkan pada level DBMS melalui `CHECK` *constraints* dan divalidasi ulang di lapisan rute. |
| **R9** | Harga satuan saat *checkout* dibekukan (*Price Freezing*) | Aplikasi & Database | Baris `PRODUCT` dikunci dengan `FOR SHARE OF p`, harga efektif dihitung, divalidasi terhadap harga yang dilihat pelanggan, lalu disimpan ke `ORDER_DETAIL.ChargedPrice`. |
| **R10** | Gerai fisik boleh belum mendapat pesanan | Database | Tidak ada kewajiban pesanan pada `STORE` (gerai tanpa pesanan tampil bernilai `0` pada laporan `Q6`). |
| **R11** | Stok gerai dipotong saat *checkout* dan dipulihkan saat batal | Aplikasi & Transaksi | Baris `INVENTORY_STOCK` dikunci eksklusif (`FOR UPDATE`), dikurangi saat *checkout*, dan dikembalikan secara atomik jika status berubah menjadi `Cancelled`. |

### Matriks Hak Pembatalan Pesanan
* **Pelanggan (`customer`):** Hanya dapat membatalkan pesanan miliknya sendiri yang masih berstatus **`Processing`** (wajib mengisi alasan pembatalan).
* **Owner (`admin`):** Dapat membatalkan pesanan berstatus **`Processing`** maupun **`Shipped`** (wajib mengisi alasan pembatalan).
* **Status Final:** Pesanan yang telah berstatus **`Delivered`** atau **`Cancelled`** bersifat final dan tidak dapat diubah kembali oleh siapa pun.

---

## 🔒 6. Keamanan Aplikasi & Konkurensi Transaksi

1. **Proteksi CSRF (*Cross-Site Request Forgery*):** Fungsi `verify_csrf` dijalankan otomatis pada hook `app.before_request` untuk memvalidasi kecocokan token `csrf_token` berbasis sesi (`secrets.compare_digest`) pada seluruh 29 rute `POST`.
2. **Keamanan Kredensial (`scrypt` & `.env`):** Seluruh kata sandi pelanggan dan akun Owner di-hash menggunakan algoritma `scrypt` (`werkzeug.security.generate_password_hash`). Kredensial Owner disimpan terpisah di `.env` dan divalidasi saat aplikasi dimulai (`config.py`).
3. **Pencegahan SQL Injection:** Seluruh interaksi basis data menggunakan *parameterized queries* (`%s`) melalui `PyMySQL` tanpa interpolasi string masukan pengguna.
4. **Kontrol Konkurensi & Pencegahan *Race Condition*:**
   * Proses *checkout* mengurutkan item keranjang berdasarkan `VariantID` sebelum mengunci baris `INVENTORY_STOCK` dengan `SELECT ... FOR UPDATE` untuk mencegah *deadlock*.
   * Mekanisme *optimistic price verification* membandingkan harga yang dilihat pelanggan di keranjang (`price_<variant_id>`) dengan `EffectivePrice` aktual di database saat *checkout*; jika Owner baru saja mengubah harga atau diskon baru saja berakhir, transaksi dibatalkan secara aman dan pelanggan diberi notifikasi harga terbaru.

---

## 🌐 7. Spesifikasi Lengkap 41 Rute Aplikasi

Aplikasi menyediakan **41 rute HTTP** (di luar berkas statis), dengan `GET /api/prices` sebagai endpoint JSON untuk pembaruan harga *real-time* dan 40 rute lainnya merender templat HTML Jinja2:

### A. Autentikasi & Manajemen Sesi (7 Rute — `routes/auth.py`)
| Metode | Rute | Akses | Fungsi |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Publik | Mengarahkan ke `/admin/dashboard` (jika Owner) atau `/customer/catalog`. |
| `GET` | `/login` | Publik | Menampilkan halaman login pelanggan, registrasi, lupa sandi, dan login Owner. |
| `POST` | `/login/customer` | Publik | Autentikasi pelanggan berdasarkan email dan `PasswordHash`. |
| `POST` | `/login/admin` | Publik | Autentikasi Owner berdasarkan kredensial di `.env`. |
| `POST` | `/register` | Publik | Pendaftaran akun pelanggan baru dengan pembuatan ID otomatis (`C06`, dst.). |
| `POST` | `/forgot-password` | Publik | Mengirim permohonan reset sandi ke `reset_inbox.json` untuk ditinjau Owner. |
| `GET` | `/logout` | Terautentikasi | Menghapus sesi aktif (`session.clear()`) dan kembali ke `/login`. |

### B. Portal Pelanggan & Storefront (11 Rute — `routes/customer.py`)
| Metode | Rute | Akses | Fungsi |
| :--- | :--- | :--- | :--- |
| `GET` | `/customer/catalog` | Publik | Menampilkan katalog produk, pencarian, dan filter merek/kategori. |
| `GET` | `/customer/product/<product_id>` | Publik | Menampilkan detail produk, varian ukuran EU, dan matriks stok lintas gerai. |
| `GET` | `/api/prices` | Publik (JSON) | Mengembalikan harga dasar, status diskon aktif, dan `EffectivePrice` semua produk. |
| `GET` | `/customer/cart` | Publik | Menampilkan isi keranjang sesi dan mengevaluasi kecukupan stok tiap gerai. |
| `POST` | `/customer/cart/add` | Publik | Menambahkan varian ukuran ke keranjang (maksimal 99 unit per varian). |
| `POST` | `/customer/cart/remove/<variant_id>` | Publik | Menghapus satu varian dari keranjang. |
| `POST` | `/customer/cart/clear` | Publik | Mengosongkan seluruh isi keranjang sesi. |
| `POST` | `/customer/checkout` | Pelanggan | Mengeksekusi transaksi *Ship-from-Store* atomik, membekukan harga, dan memotong stok. |
| `GET/POST` | `/customer/profile` | Pelanggan | Menampilkan dan memperbarui nama, nomor telepon, serta alamat pengiriman pelanggan. |
| `GET` | `/customer/orders` | Pelanggan | Menampilkan riwayat pesanan pelanggan beserta rincian item dan harga beku. |
| `POST` | `/customer/orders/<int:order_id>/cancel` | Pelanggan | Membatalkan pesanan berstatus `Processing` (dengan alasan) dan memulihkan stok. |

### C. Portal Internal Owner / Admin (23 Rute — `routes/admin.py`)
| Metode | Rute | Akses | Fungsi |
| :--- | :--- | :--- | :--- |
| `GET` | `/admin/dashboard` | Owner | Menampilkan KPI omzet, antrean pesanan, stok kritis ($\le 3$), dan inbox reset sandi. |
| `POST` | `/admin/inbox/<req_id>/reply` | Owner | Menyetujui reset sandi pelanggan dan menerbitkan sandi sementara acak sekali tampil. |
| `POST` | `/admin/inbox/<req_id>/reject` | Owner | Menolak permohonan reset sandi pada inbox. |
| `POST` | `/admin/inbox/<req_id>/delete` | Owner | Menghapus entri riwayat permohonan reset sandi dari inbox. |
| `GET` | `/admin/stock` | Owner | Menampilkan matriks persediaan lintas gerai dengan filter cabang dan kategori. |
| `POST` | `/admin/stock/<int:stock_id>/update` | Owner | Memperbarui saldo stok fisik (`Quantity >= 0`) pada baris inventaris tertentu. |
| `POST` | `/admin/stock/add` | Owner | Menambahkan atau menambah saldo alokasi stok varian ke gerai (`UPSERT`). |
| `POST` | `/admin/stock/<int:stock_id>/delete` | Owner | Menghapus baris alokasi stok jika tidak terikat pesanan aktif. |
| `GET` | `/admin/orders` | Owner | Menampilkan seluruh pesanan lintas gerai dengan filter status pengiriman. |
| `POST` | `/admin/orders/<int:order_id>/status` | Owner | Memperbarui status pesanan (`Shipped`, `Delivered`, atau `Cancelled` + alasan). |
| `GET` | `/admin/master` | Owner | Menampilkan master data produk, varian, diskon berjangka, gerai, dan pelanggan. |
| `POST` | `/admin/master/product/add` | Owner | Menambahkan entitas produk baru ke tabel `PRODUCT`. |
| `POST` | `/admin/master/variant/add` | Owner | Menambahkan varian ukuran (EU) dan SKU unik ke tabel `PRODUCT_VARIANT`. |
| `POST` | `/admin/master/product/<product_id>/price` | Owner | Mengubah `BasePrice` katalog tanpa memengaruhi `ChargedPrice` pesanan lama. |
| `POST` | `/admin/master/product/<product_id>/discount` | Owner | Mengatur atau menghapus persentase serta masa berlaku diskon produk. |
| `POST` | `/admin/master/product/<product_id>/delete` | Owner | Menghapus produk (dilindungi `ON DELETE RESTRICT` jika masih memiliki varian). |
| `POST` | `/admin/master/variant/<variant_id>/delete` | Owner | Menghapus varian (dilindungi `ON DELETE RESTRICT` jika terikat stok/pesanan). |
| `POST` | `/admin/customer/<customer_id>/reset-password` | Owner | Mereset kata sandi pelanggan secara langsung dengan kata sandi sementara acak. |
| `POST` | `/admin/customer/<customer_id>/delete` | Owner | Menghapus akun pelanggan (dilindungi `ON DELETE RESTRICT` jika memiliki pesanan). |
| `GET` | `/admin/reports` | Owner | Mengeksekusi dan menampilkan 8 laporan analitis SQL (`Q1`–`Q8`). |
| `GET` | `/admin/testing` | Owner | Menampilkan panel 11 skenario uji integritas basis data (`C1`–`C11`). |
| `POST` | `/admin/testing/run/<test_code>` | Owner | Menjalankan satu skenario uji *constraint* dan menangkap kode error MySQL. |
| `POST` | `/admin/testing/run-all` | Owner | Menjalankan seluruh 11 skenario uji *constraint* (`C1`–`C11`) sekaligus. |

---

## 📊 8. Kueri SQL, Laporan Analitis (Q1–Q8), & Uji Integritas (C1–C11)

Seluruh kueri SQL juga terdokumentasi di dalam `backend/database/Querry.sql` dan terintegrasi langsung ke antarmuka Owner:

### 8 Laporan Analitis (`queries/analytical_queries.py` $\rightarrow$ `/admin/reports`)
* **`Q1` — Riwayat Transaksi & Audit Harga Beku:** Menggabungkan 5 tabel (`CUSTOMER`, `ORDERS`, `ORDER_DETAIL`, `PRODUCT_VARIANT`, `PRODUCT`) untuk membandingkan `BasePrice` katalog saat ini dengan `ChargedPrice` saat *checkout*.
* **`Q2` — Pelanggan Terdaftar Belum Pernah Berbelanja:** Menggunakan `LEFT JOIN` antara `CUSTOMER` dan `ORDERS` (`WHERE o.OrderID IS NULL`) untuk membuktikan aturan `R2`.
* **`Q3` — Top 5 Varian Produk Terlaris:** Agregasi `SUM(Quantity)` dan pendapatan varian pada pesanan valid (`OrderStatus <> 'Cancelled'`).
* **`Q4` — Omzet Penjualan per Merek di Atas Rp2.000.000:** Menggunakan `GROUP BY` pada `BRAND` dengan penyaringan agregat `HAVING SUM(...) > 2000000`.
* **`Q5` — Varian Produk yang Belum Pernah Dipesan:** Menggunakan `LEFT JOIN` dari `PRODUCT` & `PRODUCT_VARIANT` ke `ORDER_DETAIL` untuk membuktikan aturan `R4`.
* **`Q6` — Kinerja Pemenuhan Pesanan per Gerai (*Ship-from-Store*):** Menghitung jumlah transaksi, total omzet, rata-rata, nilai minimum, dan maksimum transaksi di setiap cabang `STORE` (`R10`).
* **`Q7` — Visibilitas Stok Lintas Gerai per Kategori:** Menampilkan matriks stok seluruh cabang dengan klasifikasi status otomatis (*Habis*, *Menipis*, *Aman*).
* **`Q8` — Audit Konsistensi `TotalAmount`:** Memverifikasi kesesuaian nilai kolom turunan `ORDERS.TotalAmount` terhadap hasil kalkulasi `SUM(od.Quantity * od.ChargedPrice)`.

### 11 Skenario Uji *Constraint* (`queries/constraint_tests.py` $\rightarrow$ `/admin/testing`)
* **`C1`:** *Duplicate Primary Key* pada `CUSTOMER` (`Error 1062`).
* **`C2`:** Pelanggaran `UNIQUE` pada `CUSTOMER.Email` (`Error 1062`).
* **`C3`:** Pelanggaran `FOREIGN KEY` (`BrandID` tidak terdaftar pada `PRODUCT`, `Error 1452`).
* **`C4`:** Pelanggaran `CHECK` harga dasar negatif (`BasePrice < 0`, `Error 3819`).
* **`C5`:** Pelanggaran `ON DELETE RESTRICT` saat menghapus pelanggan yang memiliki pesanan (`Error 1451`).
* **`C6`:** Pelanggaran `UNIQUE (OrderID, VariantID)` pada `ORDER_DETAIL` (`Error 1062`).
* **`C7`:** Pelanggaran `CHECK` pembatalan pesanan tanpa `CancelReason` (`Error 3819`).
* **`C8`:** Pelanggaran `CHECK` saldo stok fisik negatif (`Quantity < 0`, `Error 3819`).
* **`C9`:** Pelanggaran `CHECK` domain nilai `OrderStatus` tidak valid (`Error 3819`).
* **`C10`:** Pelanggaran `CHECK` persentase diskon $\ge 100\%$ (`Error 3819`).
* **`C11`:** Pelanggaran `CHECK` diskon aktif tanpa mengisi periode `DiscountStart` dan `DiscountEnd` (`Error 3819`).

---

## 🚀 9. Panduan Instalasi, Konfigurasi, & Menjalankan Aplikasi

### Prasyarat Sistem
* **Python** versi `3.10` atau lebih baru.
* **MySQL Server** versi `8.0.16` atau lebih baru (wajib mendukung `CHECK` *constraints* standar SQL) atau MariaDB `10.5+`.

### Langkah 1: Impor Skema & Data Awal Basis Data
1. Jalankan layanan MySQL Server (melalui MySQL Service, XAMPP, atau Laragon).
2. Impor berkas DDL & data awal `backend/database/project_sportstation_DB.sql` menggunakan MySQL Workbench, phpMyAdmin, atau terminal:
   ```bash
   mysql -u root -p < "Basis Data Sports Station/backend/database/project_sportstation_DB.sql"
   ```
   *(Skrip ini otomatis membuat basis data `sports_station_db`, 9 tabel, seluruh constraint, 3 trigger, dan data awal).*

### Langkah 2: Buat *Virtual Environment* & Instal Dependensi
Buka terminal pada direktori `Basis Data Sports Station/backend`:
```bash
cd "Basis Data Sports Station/backend"
python -m venv venv

# Aktivasi di Windows (PowerShell):
venv\Scripts\activate
# (Jika skrip PowerShell diblokir, jalankan: Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser)

# Aktivasi di Linux / macOS:
source venv/bin/activate

# Instal seluruh pustaka Python:
pip install -r requirements.txt
```

### Langkah 3: Konfigurasi Berkas `.env`
Salin `.env.example` menjadi `.env` di dalam folder `backend/` dan sesuaikan dengan konfigurasi MySQL lokal Anda:
```env
FLASK_DEBUG=false
HOST=127.0.0.1
SECRET_KEY=ganti-dengan-string-acak-yang-kuat

DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=password_mysql_anda
DB_NAME=sports_station_db

OWNER_EMAIL=owner@sportsstation.id
OWNER_NAME=Owner Sports Station
OWNER_PASSWORD_HASH=scrypt:32768:8:1$...
```
*(Catatan: Jika menggunakan XAMPP/Laragon tanpa password `root`, biarkan `DB_PASSWORD=` kosong. Untuk membuat hash kata sandi Owner baru, jalankan `python make_owner_hash.py`).*

### Langkah 4: Jalankan Aplikasi Web
```bash
python sport.py
```
Buka peramban (*browser*) dan akses **`http://127.0.0.1:5000`**.

---

## 🧪 10. Verifikasi Otomatis Sistem (`verify_system.py`)

Proyek ini dilengkapi skrip pengujian otomatis `backend/verify_system.py` yang menguji seluruh alur *end-to-end* melalui HTTP *test client* Flask sekaligus melakukan *cleanup* data uji setelah selesai:

```bash
cd "Basis Data Sports Station/backend"
python verify_system.py
```

Cakupan pengujian otomatis yang dijalankan:
1. Verifikasi integritas 9 tabel, *trigger*, dan 11 *constraint* database (`C1`–`C11`).
2. Pengujian registrasi pelanggan baru (`R2`), login pelanggan, pembaruan profil & alamat (`R6`), serta autentikasi Owner berbasis `.env`.
3. Pengujian keranjang, penolakan *checkout* saat stok gerai tidak mencukupi (`R7`), keberhasilan *checkout* atomik dengan pembekuan harga (`R9`) dan pemotongan stok (`R11`).
4. Pengujian pembatalan pesanan dengan alasan wajib serta pemulihan otomatis saldo stok gerai (`R11`).
5. Verifikasi eksekusi 8 kueri analitis (`Q1`–`Q8`) dan kesesuaian saldo `ORDERS.TotalAmount` (`Q8`).