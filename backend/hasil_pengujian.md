# Hasil Pengujian Otomatis (verify_system.py)

Dijalankan: 2026-12-02 00:28:38 | Lulus: 58 | Gagal: 0

## Koneksi aplikasi dengan database

| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |
|----|-----------|---------------|-----------------------|--------------|--------|
| 1 | 9 tabel terdeteksi | SHOW TABLES pada sports_station_db | 9 tabel terbentuk | 9 tabel terdeteksi | Berhasil |
| 2 | Katalog tampil (200) | GET /customer/catalog | Data produk dari DB tampil (HTTP 200) | HTTP 200, data tampil | Berhasil |
| 3 | Detail produk tampil (200) | GET /customer/product/P01 | Detail produk dan stok per gerai tampil | HTTP 200, data tampil | Berhasil |
| 4 | GET /admin/dashboard (200) | GET /admin/dashboard sebagai Owner | Halaman tampil dari DB tanpa galat | HTTP 200 | Berhasil |
| 5 | GET /admin/stock (200) | GET /admin/stock sebagai Owner | Halaman tampil dari DB tanpa galat | HTTP 200 | Berhasil |
| 6 | GET /admin/orders (200) | GET /admin/orders sebagai Owner | Halaman tampil dari DB tanpa galat | HTTP 200 | Berhasil |
| 7 | GET /admin/master (200) | GET /admin/master sebagai Owner | Halaman tampil dari DB tanpa galat | HTTP 200 | Berhasil |
| 8 | GET /admin/reports (200) | GET /admin/reports sebagai Owner | Halaman tampil dari DB tanpa galat | HTTP 200 | Berhasil |
| 9 | GET /admin/testing (200) | GET /admin/testing sebagai Owner | Halaman tampil dari DB tanpa galat | HTTP 200 | Berhasil |

## Input data valid

| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |
|----|-----------|---------------|-----------------------|--------------|--------|
| 10 | Pelanggan: sandi benar diterima | Login arya@mail.com dengan sandi benar | Diterima | Login berhasil | Berhasil |
| 11 | R6: alamat tidak harus unik (dua pelanggan boleh beralamat sama) | Dua pelanggan dengan alamat yang sama | Diterima | Kedua pelanggan tersimpan | Berhasil |
| 12 | Login Owner (.env) berhasil | Login Owner dengan kredensial dari .env | Diterima | Login Owner berhasil | Berhasil |
| 13 | Nama produk bertanda petik: dialog konfirmasi aman (tidak memutus JavaScript) | Produk bernama Nike 'Dawn' | Dialog hapus tetap valid | Dialog valid | Berhasil |

## Input data tidak valid

| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |
|----|-----------|---------------|-----------------------|--------------|--------|
| 14 | Pelanggan: sandi salah ditolak | Login arya@mail.com dengan sandi salah | Ditolak | Ditolak, kredensial tidak valid | Berhasil |
| 15 | Registrasi: email tidak valid ditolak | Registrasi dengan email 'bukan-email' | Ditolak | Ditolak, format email tidak valid | Berhasil |
| 16 | Registrasi: nomor telepon bukan angka ditolak | Registrasi dengan telepon 'abc' | Ditolak | Ditolak, telepon harus angka | Berhasil |
| 17 | Keranjang: total kuantitas satu varian dibatasi 99 | Tambah V01 sebanyak 99 unit dua kali | Total tetap 99 | Total 99, penambahan kedua ditolak | Berhasil |
| 18 | Diskon 100% ditolak | Atur diskon 100% | Ditolak | Ditolak, harus di bawah 100 | Berhasil |
| 19 | Akhir diskon di masa lalu ditolak | Atur diskon dengan waktu berakhir di masa lalu | Ditolak | Ditolak | Berhasil |

## Primary key

| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |
|----|-----------|---------------|-----------------------|--------------|--------|
| 20 | C1 Duplicate Primary Key | INSERT INTO CUSTOMER VALUES ('C01','Uji','uji@mail.com','08111','Alamat','x') | Error 1062 (Duplicate entry C01) | Ditolak DBMS: [1062] Duplicate entry 'C01' for key 'customer.PRIMARY' | Berhasil |

## Foreign key

| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |
|----|-----------|---------------|-----------------------|--------------|--------|
| 21 | DELETE pelanggan berpesanan ditolak (RESTRICT) | Owner: hapus pelanggan C01 yang punya pesanan | Ditolak (ON DELETE RESTRICT) | Ditolak oleh FOREIGN KEY | Berhasil |
| 22 | C3 Foreign Key Tidak Valid | INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID) VALUES ('P98','Uji',1000000,'B99','K01') | Error 1452 (Cannot add child row: fk_product_brand) | Ditolak DBMS: [1452] Cannot add or update a child row: a foreign key constraint fails (`sports_station_db`.`product`, CONSTRAINT `fk_product_brand` FOREIGN KEY (`BrandID`) REFERENCES `brand` (`BrandID`) ON DELETE RESTRICT ON UPDATE CASCADE) | Berhasil |
| 23 | C5 ON DELETE RESTRICT | DELETE FROM CUSTOMER WHERE CustomerID = 'C01' | Error 1451 (Cannot delete parent row: fk_orders_customer) | Ditolak DBMS: [1451] Cannot delete or update a parent row: a foreign key constraint fails (`sports_station_db`.`orders`, CONSTRAINT `fk_orders_customer` FOREIGN KEY (`CustomerID`) REFERENCES `customer` (`CustomerID`) ON DELETE RESTRICT ON UPDATE CASCADE) | Berhasil |

## Constraint yang digunakan

| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |
|----|-----------|---------------|-----------------------|--------------|--------|
| 24 | Tidak ada sandi polos di kolom PasswordHash | Periksa seluruh baris CUSTOMER.PasswordHash | Hanya berisi hash (scrypt/pbkdf2) | Semua baris berupa hash | Berhasil |
| 25 | Salt unik: tidak ada dua hash yang sama | Bandingkan seluruh PasswordHash | Tidak ada hash yang sama | Semua hash berbeda | Berhasil |
| 26 | C2 UNIQUE Constraint Email | INSERT INTO CUSTOMER VALUES ('C91','Uji','arya@mail.com','08111','Alamat','x') | Error 1062 (uq_customer_email) | Ditolak DBMS: [1062] Duplicate entry 'arya@mail.com' for key 'customer.uq_customer_email' | Berhasil |
| 27 | C4 CHECK Constraint Harga Negatif | INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID) VALUES ('P98','Uji',-50000,'B01','K01') | Error 3819 (chk_product_baseprice violated) | Ditolak DBMS: [3819] Check constraint 'chk_product_baseprice' is violated. | Berhasil |
| 28 | C6 UNIQUE (OrderID, VariantID) | INSERT INTO ORDER_DETAIL VALUES (1001, 3, 'V01', 1, 1500000) | Error 1062 (uq_order_variant) | Ditolak DBMS: [1062] Duplicate entry '1001-V01' for key 'order_detail.uq_order_variant' | Berhasil |
| 29 | C7 CHECK Pembatalan Tanpa Alasan | UPDATE ORDERS SET OrderStatus = 'Cancelled', CancelReason = NULL WHERE OrderID = 1004 | Error 3819 (chk_orders_cancel violated) | Ditolak DBMS: [3819] Check constraint 'chk_orders_cancel' is violated. | Berhasil |
| 30 | C8 CHECK Stok Fisik Negatif | UPDATE INVENTORY_STOCK SET Quantity = -1 WHERE StockID = 1 | Error 3819 (chk_stock_qty violated) | Ditolak DBMS: [3819] Check constraint 'chk_stock_qty' is violated. | Berhasil |
| 31 | C9 CHECK Status Pesanan Invalid | UPDATE ORDERS SET OrderStatus = 'Hilang' WHERE OrderID = 1004 | Error 3819 (chk_orders_status violated) | Ditolak DBMS: [3819] Check constraint 'chk_orders_status' is violated. | Berhasil |
| 32 | C10 CHECK Persentase Diskon >= 100% | UPDATE PRODUCT SET DiscountPercent = 100, DiscountStart = NOW(), DiscountEnd = NOW() + INTERVAL 1 DAY WHERE ProductID = 'P01' | Error 3819 (chk_product_discount violated) | Ditolak DBMS: [3819] Check constraint 'chk_product_discount' is violated. | Berhasil |
| 33 | C11 CHECK Diskon Tanpa Periode Berlaku | UPDATE PRODUCT SET DiscountPercent = 10, DiscountStart = NULL, DiscountEnd = NULL WHERE ProductID = 'P01' | Error 3819 (chk_product_discount_period violated) | Ditolak DBMS: [3819] Check constraint 'chk_product_discount_period' is violated. | Berhasil |

## Operasi CRUD

| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |
|----|-----------|---------------|-----------------------|--------------|--------|
| 34 | R6: ubah alamat lewat web -> kolom Address di DB berubah | Profil Saya: ubah alamat pelanggan C01 (UPDATE) | Address di DB berubah | Address di DB berubah | Berhasil |
| 35 | Setelah konfirmasi harga terbaru -> pesanan terbit | Checkout dengan harga terbaru (INSERT ORDERS dan ORDER_DETAIL) | Pesanan tersimpan | Pesanan terbit | Berhasil |
| 36 | Pesanan Processing dapat dibatalkan dengan alasan | Pelanggan membatalkan pesanan dengan alasan (UPDATE) | Status Cancelled | Dibatalkan | Berhasil |
| 37 | UPDATE harga lewat web -> BasePrice di DB berubah | Owner: Ubah Harga P01 (UPDATE) | BasePrice di DB berubah | Berubah | Berhasil |
| 38 | INSERT produk lewat web -> baris ada di DB | Owner: tambah produk P98 (INSERT) | Baris ada di PRODUCT | Baris tersimpan | Berhasil |
| 39 | DELETE produk lewat web -> baris hilang dari DB | Owner: hapus produk P98 (DELETE) | Baris hilang dari PRODUCT | Baris terhapus | Berhasil |
| 40 | Atur diskon lewat web -> kolom diskon di DB terisi | Owner: Atur Diskon 10% P01 (UPDATE) | Kolom diskon terisi | Terisi | Berhasil |
| 41 | Diskon 0 menghapus diskon di DB | Atur diskon 0 (UPDATE) | Kolom diskon kembali kosong | Kosong | Berhasil |

## Query utama dan aturan bisnis (R1-R11)

| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |
|----|-----------|---------------|-----------------------|--------------|--------|
| 42 | R7: gerai tanpa stok cukup (S01) tidak dapat dipilih | Keranjang berisi V05, buka menu gerai | S01 (stok 0) nonaktif | S01 nonaktif | Berhasil |
| 43 | R7: gerai dengan stok cukup (S02) dipilih otomatis | Keranjang berisi V05, buka menu gerai | S02 aktif dan terpilih | S02 terpilih otomatis | Berhasil |
| 44 | R10: gerai S05 belum menerima pesanan satu pun | COUNT pesanan untuk S05 | 0 pesanan | 0 pesanan | Berhasil |
| 45 | R3: tidak ada pesanan tanpa item | Kueri audit pesanan tanpa ORDER_DETAIL | 0 baris | 0 baris | Berhasil |
| 46 | Harga berubah setelah keranjang dilihat -> checkout ditolak | Owner menurunkan harga setelah keranjang dilihat, pelanggan checkout | Ditolak dan diminta konfirmasi harga baru | Ditolak, pesan harga berubah | Berhasil |
| 47 | Tidak ada pesanan baru & stok tidak terpotong | Setelah checkout ditolak | Jumlah pesanan dan stok tetap | Tidak ada perubahan | Berhasil |
| 48 | ChargedPrice = harga yang dikonfirmasi pelanggan | Bandingkan ChargedPrice dengan harga konfirmasi (R9) | Sama | Sama | Berhasil |
| 49 | Trigger: TotalAmount = Quantity x ChargedPrice | Baca ORDERS.TotalAmount setelah checkout | Sama dengan Quantity x ChargedPrice | Sama | Berhasil |
| 50 | R11: stok gerai terpotong sesuai kuantitas | Stok S01/V01 setelah memesan 2 unit | Berkurang 2 | Berkurang 2 | Berhasil |
| 51 | Harga katalog naik lagi -> ChargedPrice pesanan lama tetap | UPDATE BasePrice setelah pesanan dibuat (R9) | ChargedPrice lama tidak berubah | Tidak berubah | Berhasil |
| 52 | Stok gerai kembali ke saldo awal | Stok setelah pembatalan (R11) | Kembali ke saldo awal | Kembali | Berhasil |
| 53 | Keranjang menampilkan harga setelah diskon 20% | Diskon 20% aktif pada P01, buka keranjang | Harga diskon tampil | Harga diskon tampil | Berhasil |
| 54 | Checkout dengan harga diskon berhasil | Checkout memakai harga diskon | Pesanan terbit | Pesanan terbit | Berhasil |
| 55 | ChargedPrice pesanan tetap harga diskon setelah diskon hangus | Diskon dihanguskan setelah checkout (R9) | ChargedPrice tetap harga diskon | Tetap harga diskon | Berhasil |
| 56 | Pesanan baru setelah diskon hangus memakai harga dasar | Tambah ke keranjang setelah diskon hangus | Harga dasar | Harga dasar | Berhasil |
| 57 | Diskon hangus di antara keranjang dan checkout -> checkout ditolak | Diskon hangus setelah keranjang dilihat, lalu checkout | Ditolak dan diminta konfirmasi | Ditolak | Berhasil |
| 58 | Stok kembali setelah pesanan diskon dibatalkan | Batalkan pesanan berdiskon | Stok kembali | Stok kembali | Berhasil |
