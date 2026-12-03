# Rute aplikasi Sports Station

Aplikasi Flask memiliki 41 rute (di luar berkas statis). Semua halaman dirender di server dengan Jinja2. Satu-satunya endpoint JSON adalah `GET /api/prices`.

## Aturan umum

### Hak akses

| Tingkat | Arti |
| --- | --- |
| Publik | Dapat dibuka tanpa login |
| Pelanggan | Sesi login pelanggan (`role = customer`) |
| Owner | Sesi login Owner (`role = admin`); pelanggan yang membuka halaman ini diarahkan keluar dengan pesan akses ditolak |

### Formulir dan CSRF

Semua permintaan `POST` wajib membawa token CSRF yang tertanam di formulir. Permintaan tanpa token yang cocok ditolak sebelum mencapai rute.

### Status dan pesan

Hasil tindakan ditampilkan sebagai pesan *flash* pada halaman berikutnya. Pelanggaran integritas database (misalnya Error 1451 pada penghapusan) ditangkap dan diubah menjadi pesan yang mudah dipahami.

## Autentikasi

| Metode | Rute | Akses | Fungsi |
| --- | --- | --- | --- |
| GET | `/` | Publik | Mengarahkan ke katalog atau dashboard sesuai peran |
| GET | `/login` | Publik | Halaman masuk dan registrasi |
| POST | `/login/customer` | Publik | Login pelanggan (verifikasi hash scrypt) |
| POST | `/login/admin` | Publik | Login Owner (dicocokkan dengan `.env`) |
| POST | `/register` | Publik | Registrasi pelanggan baru; memvalidasi format email dan telepon angka |
| POST | `/forgot-password` | Publik | Mengajukan permohonan reset sandi ke inbox Owner |
| GET | `/logout` | Login | Mengakhiri sesi |

## Portal pelanggan

| Metode | Rute | Akses | Fungsi |
| --- | --- | --- | --- |
| GET | `/customer/catalog` | Publik | Katalog dengan filter merek, kategori, dan pencarian nama |
| GET | `/customer/product/<product_id>` | Publik | Detail produk, varian, dan stok per gerai (Aman, Menipis, Habis) |
| GET | `/api/prices` | Publik | JSON harga dasar, harga efektif, dan status diskon semua produk |
| GET | `/customer/cart` | Publik | Isi keranjang dan pilihan gerai; gerai dengan stok kurang dinonaktifkan |
| POST | `/customer/cart/add` | Publik | Menambah item; varian sama digabung, maksimal 99 unit per varian |
| POST | `/customer/cart/remove/<variant_id>` | Publik | Menghapus satu item dari keranjang |
| POST | `/customer/cart/clear` | Publik | Mengosongkan keranjang |
| POST | `/customer/checkout` | Pelanggan | Membuat pesanan dalam satu transaksi atomik, membekukan harga, memotong stok |
| GET, POST | `/customer/profile` | Pelanggan | Melihat dan mengubah nama, telepon, dan alamat |
| GET | `/customer/orders` | Pelanggan | Riwayat dan status pesanan |
| POST | `/customer/orders/<order_id>/cancel` | Pelanggan | Membatalkan pesanan `Processing` dengan alasan; stok dikembalikan |

Keranjang disimpan di sesi peramban, bukan di database. Item baru masuk ke database saat checkout.

## Portal Owner

| Metode | Rute | Fungsi |
| --- | --- | --- |
| GET | `/admin/dashboard` | Ringkasan omzet valid, jumlah pesanan, antrean pemrosesan, stok kritis, dan inbox reset sandi |
| POST | `/admin/inbox/<req_id>/reply` | Menyetujui permohonan reset dan menerbitkan sandi sementara acak (tampil sekali) |
| POST | `/admin/inbox/<req_id>/reject` | Menolak permohonan reset |
| POST | `/admin/inbox/<req_id>/delete` | Menghapus entri inbox |
| GET | `/admin/stock` | Matriks stok lintas gerai |
| POST | `/admin/stock/<stock_id>/update` | Menyesuaikan saldo stok (UPDATE) |
| POST | `/admin/stock/add` | Menambah alokasi stok varian pada gerai (INSERT) |
| POST | `/admin/stock/<stock_id>/delete` | Menghapus baris stok (DELETE) |
| GET | `/admin/orders` | Daftar pesanan dan alur status |
| POST | `/admin/orders/<order_id>/status` | Mengubah status: `Shipped`, `Delivered`, atau `Cancelled` (dengan alasan) |
| GET | `/admin/master` | Master data produk, varian, dan pelanggan |
| POST | `/admin/master/product/add` | Menambah produk (INSERT) |
| POST | `/admin/master/variant/add` | Menambah varian ukuran (INSERT) |
| POST | `/admin/master/product/<product_id>/price` | Mengubah harga dasar (UPDATE) |
| POST | `/admin/master/product/<product_id>/discount` | Mengatur persentase dan masa berlaku diskon (UPDATE) |
| POST | `/admin/master/product/<product_id>/delete` | Menghapus produk (DELETE; ditolak jika masih dipakai) |
| POST | `/admin/master/variant/<variant_id>/delete` | Menghapus varian (DELETE; ditolak jika masih dipakai) |
| POST | `/admin/customer/<customer_id>/reset-password` | Mengatur ulang sandi pelanggan |
| POST | `/admin/customer/<customer_id>/delete` | Menghapus pelanggan (DELETE; ditolak jika punya pesanan) |
| GET | `/admin/reports` | Hasil langsung delapan kueri analitis Q1-Q8 |
| GET | `/admin/testing` | Panel uji constraint C1-C11 |
| POST | `/admin/testing/run/<test_code>` | Menjalankan satu uji constraint |
| POST | `/admin/testing/run-all` | Menjalankan seluruh uji C1-C11 |

## Contoh respons `GET /api/prices`

```json
{
  "P01": {
    "ProductID": "P01",
    "BasePrice": 1800000.0,
    "DiscountPercent": 0.0,
    "DiscountActive": false,
    "DiscountEnd": null,
    "EffectivePrice": 1800000.0
  }
}
```

Kunci objek adalah `ProductID`. Skrip `frontend/static/js/live-price.js` memanggil endpoint ini tiap 4 detik dan memperbarui harga di halaman katalog dan detail tanpa memuat ulang.
