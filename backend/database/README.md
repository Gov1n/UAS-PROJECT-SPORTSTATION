# SQL Sports Station

| Berkas | Fungsi |
| --- | --- |
| [`project_sportstation_DB.sql`](project_sportstation_DB.sql) | Membuat database `sports_station_db`, 9 tabel, constraint, 3 trigger, 3 indeks, dan seluruh data contoh. Aman dijalankan ulang karena menghapus tabel lama dari tabel anak ke tabel induk sebelum membangun ulang. |
| [`Querry.sql`](Querry.sql) | Kueri Tahap 5 dan uji constraint Tahap 7. Dijalankan setelah skrip database. |

## Urutan menjalankan

1. Impor `project_sportstation_DB.sql` dari folder proyek.
2. Buka `Querry.sql` di MySQL Workbench dan jalankan per bagian (sorot satu kueri, lalu Ctrl+Enter).

```bash
mysql -u root -p < database/project_sportstation_DB.sql
```

Memerlukan MySQL **8.0.16 atau lebih baru**. MariaDB tidak didukung.

## Isi `Querry.sql`

### Bagian A: operasi dasar

| Kode | Klausa | Keterangan |
| --- | --- | --- |
| A1 | SELECT, WHERE, ORDER BY | Produk berharga dasar di atas Rp1.700.000, termahal dulu |
| A2 | DISTINCT, INNER JOIN | Pelanggan unik yang pernah bertransaksi |
| A3 | INSERT | Mendaftarkan pelanggan uji C90 |
| A4 | UPDATE | Koreksi nama C01 di satu baris, semua pesanannya memakai nama baru (tanpa anomali pembaruan) |
| A5 | DELETE | Menghapus pelanggan uji C90 |
| A6 | INSERT, UPDATE, DELETE pada PRODUCT | Menaikkan harga katalog dan membuktikan harga beku di nota lama (R9) |

Bagian A mengembalikan data uji ke keadaan awal sehingga aman dijalankan ulang.

### Bagian B: delapan kueri analitis

Hasilnya identik dengan halaman **Laporan Analitis** (`/admin/reports`).

| Kode | Kebutuhan informasi | Teknik |
| --- | --- | --- |
| Q1 | Riwayat transaksi dan perbandingan harga katalog dengan harga beku | INNER JOIN 5 tabel |
| Q2 | Pelanggan terdaftar yang belum pernah berbelanja | LEFT JOIN, IS NULL |
| Q3 | Lima varian terlaris dari pesanan valid | SUM, GROUP BY, ORDER BY, LIMIT |
| Q4 | Omzet per merek di atas Rp2.000.000 | COUNT DISTINCT, SUM, GROUP BY, HAVING |
| Q5 | Varian yang belum pernah dipesan | Dua LEFT JOIN berurutan |
| Q6 | Kinerja pemenuhan per gerai | COUNT, SUM, AVG, MIN, MAX, LEFT JOIN |
| Q7 | Visibilitas stok lintas gerai per kategori | INNER JOIN, CASE WHEN (Habis, Menipis, Aman) |
| Q8 | Audit konsistensi `TotalAmount` | LEFT JOIN, SUM, CASE WHEN |

### Bagian C: uji constraint

Sebelas skenario pelanggaran yang semuanya harus **ditolak MySQL**. Jalankan satu per satu dan perhatikan kode galat di panel Output.

| Kode | Pelanggaran | Galat yang diharapkan |
| --- | --- | --- |
| C1 | Duplicate primary key | 1062 |
| C2 | Email pelanggan ganda (UNIQUE) | 1062 |
| C3 | Foreign key tidak valid | 1452 |
| C4 | Harga negatif (CHECK) | 3819 |
| C5 | Hapus pelanggan yang punya pesanan (ON DELETE RESTRICT) | 1451 |
| C6 | Varian sama dua kali pada satu nota (UNIQUE komposit) | 1062 |
| C7 | Membatalkan pesanan tanpa alasan (CHECK) | 3819 |
| C8 | Stok negatif (CHECK) | 3819 |
| C9 | Status pesanan di luar domain (CHECK) | 3819 |
| C10 | Diskon 100 persen atau lebih (CHECK) | 3819 |
| C11 | Diskon tanpa periode berlaku (CHECK) | 3819 |

### Bagian D: diskon berjangka dan audit

| Kode | Fungsi | Hasil pada data contoh |
| --- | --- | --- |
| D1 | Produk dengan diskon aktif beserta harga efektif | 1 baris (P06) |
| D2 | Produk dengan diskon yang sudah hangus | 0 baris |
| D3 | Item pesanan yang dibayar di bawah harga dasar (bukti harga beku) | 1 baris (pesanan 1001) |
| D4 | Audit R3: pesanan tanpa item | 0 baris |

## Data contoh

| Tabel | Baris |
| --- | --- |
| `CUSTOMER` | 5 |
| `STORE` | 5 |
| `BRAND` | 5 |
| `CATEGORY` | 4 |
| `PRODUCT` | 7 |
| `PRODUCT_VARIANT` | 14 |
| `INVENTORY_STOCK` | 17 |
| `ORDERS` | 7 |
| `ORDER_DETAIL` | 10 |

Data dirancang untuk menguji seluruh aturan bisnis: pelanggan C05 belum pernah memesan (R2), gerai S05 belum menerima pesanan (R10), stok S01/V05 bernilai 0 (status Habis), pesanan 1005 berstatus `Cancelled` beserta alasannya, dan pesanan 1001 memiliki `ChargedPrice` lebih rendah dari `BasePrice` saat ini (R9).
