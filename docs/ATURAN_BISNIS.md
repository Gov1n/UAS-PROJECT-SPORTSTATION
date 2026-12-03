# Aturan bisnis Sports Station

Sebelas aturan bisnis (R1-R11) berasal dari Laporan I. Dokumen ini menjelaskan **di mana setiap aturan ditegakkan** pada implementasi dan **bagaimana mengujinya**. Kolom *Penegak* menunjukkan lapisan yang menolak pelanggaran: **Database** (constraint atau trigger MySQL), **Aplikasi** (Flask), atau keduanya.

| Aturan | Isi | Penegak | Mekanisme | Cara menguji |
| --- | --- | --- | --- | --- |
| R1 | Setiap pesanan dimiliki satu pelanggan terdaftar | Database dan Aplikasi | `ORDERS.CustomerID` NOT NULL dengan FK `fk_orders_customer`; checkout hanya untuk sesi pelanggan | Query A3; `/customer/checkout` tanpa login ditolak |
| R2 | Pelanggan terdaftar boleh belum pernah berbelanja | Database | Tidak ada constraint yang mewajibkan pesanan pada `CUSTOMER` | Query Q2 menampilkan C05 |
| R3 | Setiap pesanan memuat minimal satu item | Aplikasi | Checkout menyisipkan `ORDERS` dan `ORDER_DETAIL` dalam satu transaksi atomik (`db.transaction()`); keranjang kosong ditolak. MySQL tidak punya constraint "minimal satu baris anak" | Query D4 harus menghasilkan 0 baris |
| R4 | Produk boleh belum pernah dipesan | Database | `ORDER_DETAIL` merujuk ke varian, bukan sebaliknya | Query Q5 menampilkan varian yang belum terjual |
| R5 | Satu varian satu baris per keranjang atau nota; penambahan hanya menaikkan kuantitas | Database dan Aplikasi | UNIQUE `uq_order_variant (OrderID, VariantID)`; keranjang menggabungkan varian yang sama dan membatasi total 99 unit per varian | Uji C6; `verify_system.py` (batas 99) |
| R6 | Satu ID pelanggan satu profil; alamat bebas dan tidak harus unik | Database dan Aplikasi | `CUSTOMER.Address` tanpa UNIQUE; halaman `/customer/profile` mengubah nama, telepon, dan alamat | `verify_system.py` (dua pelanggan beralamat sama) |
| R7 | Setiap pesanan dialokasikan ke tepat satu gerai | Database dan Aplikasi | `ORDERS.StoreID` NOT NULL dengan FK `fk_orders_store`; menu gerai di keranjang hanya mengaktifkan gerai dengan stok cukup untuk seluruh isi keranjang | Keranjang berisi V05: gerai S01 (stok 0) nonaktif |
| R8 | Kuantitas beli positif; saldo stok bilangan bulat tidak negatif; harga tidak negatif | Database | `chk_detail_qty` (`Quantity > 0`), `chk_stock_qty` (`Quantity >= 0`), `chk_product_baseprice`, `chk_detail_price`, `chk_product_discount` | Uji C4, C8, C10 |
| R9 | Harga satuan saat checkout dibekukan | Aplikasi | Checkout menghitung harga efektif (setelah diskon bila aktif) dari baris `PRODUCT` yang dikunci (`FOR SHARE OF p`), lalu menyimpannya ke `ORDER_DETAIL.ChargedPrice`. Jika harga berbeda dari yang tampil di keranjang, transaksi dibatalkan dan pelanggan diminta mengonfirmasi ulang | Query A6 dan D3; `verify_system.py` (harga naik dan diskon hangus setelah checkout) |
| R10 | Gerai boleh belum mendapat pesanan | Database | Tidak ada constraint yang mewajibkan pesanan pada `STORE` | Query Q6 menampilkan S05 dengan nilai 0 |
| R11 | Stok dipotong saat checkout dan dikembalikan saat pesanan dibatalkan | Aplikasi | Checkout mengunci baris stok (`FOR UPDATE`), lalu mengurangi `INVENTORY_STOCK.Quantity`. Pembatalan mengubah status dan menambah kembali stok dalam satu transaksi | `verify_system.py` (stok berkurang, kembali saat batal) |

## Aturan tambahan pada implementasi

### Diskon berjangka

- `PRODUCT` menyimpan `DiscountPercent`, `DiscountStart`, dan `DiscountEnd`.
- Diskon hanya berlaku jika `DiscountPercent > 0` dan waktu sekarang berada di antara `DiscountStart` dan `DiscountEnd`. Setelah `DiscountEnd` lewat, katalog kembali ke `BasePrice` tanpa perlu mengubah data.
- Database menolak persentase 100 atau lebih (`chk_product_discount`, uji C10) dan diskon tanpa periode berlaku yang valid (`chk_product_discount_period`, uji C11).
- Pesanan yang dibuat saat diskon aktif tetap memakai harga diskon pada `ChargedPrice`, meskipun diskon berakhir kemudian (R9).

### Pembatalan pesanan

| Pelaku | Status yang boleh dibatalkan | Syarat |
| --- | --- | --- |
| Pelanggan | `Processing` | Alasan wajib diisi |
| Owner | `Processing` atau `Shipped` | Alasan wajib diisi |
| Siapa pun | `Delivered` atau `Cancelled` | Tidak boleh; status ini final |

Setiap pembatalan yang berhasil mengembalikan kuantitas item ke saldo stok gerai penyuplai dalam satu transaksi. Kewajiban alasan ditegakkan database melalui `chk_orders_cancel` (uji C7).

### Alur status pesanan

`Processing` → `Shipped` → `Delivered`. Dari `Processing` atau `Shipped`, pesanan dapat berpindah ke `Cancelled` oleh Owner.

### Nilai turunan `TotalAmount`

`ORDERS.TotalAmount` disimpan secara fisik agar riwayat transaksi cepat dibaca. Konsistensinya dijaga oleh tiga trigger pada `ORDER_DETAIL` (insert, update, delete) dan dibuktikan oleh query audit Q8.

### Penghapusan data

Semua foreign key memakai `ON DELETE RESTRICT`, kecuali `ORDER_DETAIL → ORDERS` yang `CASCADE`. Owner tidak dapat menghapus pelanggan, produk, varian, atau baris stok yang masih dipakai. Aplikasi menangkap MySQL Error 1451 dan menampilkan pesan penjelasan.

### Akses

- Katalog, detail produk, keranjang, dan `/api/prices` dapat dibuka tanpa login.
- Checkout, profil, dan pesanan memerlukan login pelanggan.
- Semua halaman `/admin/*` memerlukan login Owner.
- Akun Owner hanya satu dan bersama; kredensialnya dibaca dari `.env`.
