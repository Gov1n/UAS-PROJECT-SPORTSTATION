-- ============================================================================
-- QUERY SQL SPORTS STATION (Tahap 5 & Tahap 7) - Versi Final 9 Tabel
-- Jalankan SETELAH project_sportstation_DB.sql (folder database). Script ini idempoten (aman
-- dijalankan ulang karena data uji Bagian A dipulihkan di akhir bagian A).
-- Bagian A : CRUD Dasar (SELECT, WHERE, ORDER BY, DISTINCT, INSERT, UPDATE, DELETE)
-- Bagian B : 8 query analitis (identik dengan menu Laporan Analitis pada aplikasi web)
-- Bagian C : 11 skenario uji constraint (Tahap 7, identik dengan menu Uji Constraint)
-- Bagian D : 4 query diskon berjangka (R9: harga diskon beku setelah checkout)
-- ============================================================================
USE sports_station_db;

-- ============================================================================
-- BAGIAN A: OPERASI DASAR
-- ============================================================================

-- A1. [SELECT, WHERE, ORDER BY] Katalog dengan harga dasar di atas Rp1.700.000, termahal dulu.
SELECT ProductID, ProductName, BasePrice
FROM PRODUCT
WHERE BasePrice > 1700000
ORDER BY BasePrice DESC;

-- A2. [DISTINCT + INNER JOIN] Pelanggan unik yang pernah bertransaksi.
-- C01 punya 2 pesanan, DISTINCT mencegah namanya tampil ganda; C05 tersaring karena belum memesan.
SELECT DISTINCT c.CustomerID, c.CustomerName, c.Email, c.Phone
FROM CUSTOMER c
INNER JOIN ORDERS o ON c.CustomerID = o.CustomerID
ORDER BY c.CustomerID ASC;

-- A3. [INSERT] Registrasi pelanggan uji C90 (aturan R1: pelanggan terdaftar dulu sebelum memesan).
-- Kolom PasswordHash diisi hash acak unik untuk kata sandi uji (sesuai CUSTOMER di Laporan 1).
-- Pengaman agar script bisa diulang tanpa error Duplicate PK:
DELETE FROM CUSTOMER WHERE CustomerID = 'C90';
INSERT INTO CUSTOMER (CustomerID, CustomerName, Email, Phone, Address, PasswordHash)
VALUES ('C90', 'Dewa Gede Putra', 'dewa.putra@mail.com', '081233445566',
        'Jl. By Pass Ngurah Rai No. 21, Gianyar', 'scrypt:32768:8:1$Sm2YeFJ7bQwgEVVp$312b6758101b64cfaa127755a7e9e822f3082d1eb44f424e6b743516a0ba345686e1be11e1e58652617b7b36d95f5e7945afe1a7e6a38fa708429486173f2864');
SELECT CustomerID, CustomerName, Email FROM CUSTOMER WHERE CustomerID = 'C90';

-- A4. [UPDATE] Bukti nyata update anomaly tidak terjadi (Laporan I, sub-bab 3.6):
-- koreksi nama C01 cukup di satu baris CUSTOMER, dan semua pesanannya otomatis memakai nama baru.
-- Langkah 1: simpan kondisi SEBELUM update ke tabel sementara (data asli dari database).
DROP TEMPORARY TABLE IF EXISTS snapshot_c01;
CREATE TEMPORARY TABLE snapshot_c01 AS
SELECT '1. SEBELUM UPDATE' AS TahapPengujian, o.OrderID, c.CustomerID, c.CustomerName, c.Email, o.TotalAmount
FROM ORDERS o
INNER JOIN CUSTOMER c ON o.CustomerID = c.CustomerID
WHERE c.CustomerID = 'C01';

-- Langkah 2: lakukan update.
UPDATE CUSTOMER SET CustomerName = 'Cokorda Gde' WHERE CustomerID = 'C01';
UPDATE ORDERS SET OrderStatus = 'Shipped' WHERE OrderID = 1004;

-- Langkah 3: bandingkan SEBELUM dan SESUDAH dalam satu hasil (keduanya dibaca dari database).
SELECT * FROM snapshot_c01
UNION ALL
SELECT '2. SESUDAH UPDATE', o.OrderID, c.CustomerID, c.CustomerName, c.Email, o.TotalAmount
FROM ORDERS o
INNER JOIN CUSTOMER c ON o.CustomerID = c.CustomerID
WHERE c.CustomerID = 'C01'
ORDER BY 1, 2;

-- A5. [DELETE] Hapus pelanggan uji C90 yang belum punya transaksi.
-- (Menghapus C01-C04 akan ditolak FOREIGN KEY ON DELETE RESTRICT, lihat Bagian C.)
DELETE FROM CUSTOMER WHERE CustomerID = 'C90';

-- A6. [INSERT, UPDATE, DELETE pada PRODUCT + bukti harga beku R9]
INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID)
VALUES ('P99', 'Reebok Uji Coba', 1500000.00, 'B05', 'K04');
UPDATE PRODUCT SET BasePrice = 2100000.00 WHERE ProductID = 'P01';
-- Harga katalog P01 naik, tetapi ChargedPrice pada pesanan 1001 tetap Rp1.500.000:
SELECT od.OrderID, p.ProductName, p.BasePrice AS HargaKatalogBaru, od.ChargedPrice AS HargaBekuNota
FROM ORDER_DETAIL od
INNER JOIN PRODUCT_VARIANT pv ON od.VariantID = pv.VariantID
INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
WHERE p.ProductID = 'P01';
DELETE FROM PRODUCT WHERE ProductID = 'P99';

-- Pemulihan data uji agar script bisa diulang dan data kembali ke kondisi awal:
UPDATE PRODUCT SET BasePrice = 1800000.00 WHERE ProductID = 'P01';
UPDATE CUSTOMER SET CustomerName = 'Made Arya' WHERE CustomerID = 'C01';
UPDATE ORDERS SET OrderStatus = 'Processing' WHERE OrderID = 1004;
DROP TEMPORARY TABLE IF EXISTS snapshot_c01;

-- ============================================================================
-- BAGIAN B: QUERY ANALITIS (identik dengan halaman Laporan Analitis pada aplikasi)
-- ============================================================================

-- Q1. Riwayat transaksi pelanggan dan audit pembekuan harga
-- Aktor: Manajemen Eksekutif, Pelanggan Daring
-- Menghubungkan CUSTOMER, ORDERS, ORDER_DETAIL, PRODUCT_VARIANT, dan PRODUCT. Kolom HargaKatalogSaatIni dan HargaBekuSaatCheckout memperlihatkan aturan R9: harga di nota tidak ikut berubah ketika harga katalog berubah.
SELECT
    o.OrderID,
    o.OrderDate,
    c.CustomerID,
    c.CustomerName,
    o.OrderStatus,
    COALESCE(o.CancelReason, '-') AS AlasanBatal,
    pv.SKU,
    p.ProductName,
    p.BasePrice AS HargaKatalogSaatIni,
    od.ChargedPrice AS HargaBekuSaatCheckout,
    od.Quantity,
    (od.Quantity * od.ChargedPrice) AS SubtotalItem
FROM CUSTOMER c
INNER JOIN ORDERS o ON c.CustomerID = o.CustomerID
INNER JOIN ORDER_DETAIL od ON o.OrderID = od.OrderID
INNER JOIN PRODUCT_VARIANT pv ON od.VariantID = pv.VariantID
INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
ORDER BY o.OrderID ASC, od.LineNo ASC;

-- Q2. Pelanggan terdaftar yang belum pernah berbelanja
-- Aktor: Manajemen Eksekutif
-- LEFT JOIN membuktikan aturan R2: akun boleh ada tanpa pesanan (hasil: C05).
SELECT
    c.CustomerID,
    c.CustomerName,
    c.Email,
    c.Phone,
    c.Address
FROM CUSTOMER c
LEFT JOIN ORDERS o ON c.CustomerID = o.CustomerID
WHERE o.OrderID IS NULL
ORDER BY c.CustomerID;

-- Q3. 5 varian produk paling banyak terjual (pesanan valid)
-- Aktor: Manajemen Eksekutif
-- Pesanan berstatus Cancelled tidak dihitung sebagai terjual.
SELECT
    pv.VariantID,
    pv.SKU,
    p.ProductName,
    pv.Size,
    SUM(od.Quantity) AS TotalUnitTerjual,
    SUM(od.Quantity * od.ChargedPrice) AS TotalPendapatanVarian
FROM ORDER_DETAIL od
INNER JOIN ORDERS o ON od.OrderID = o.OrderID
INNER JOIN PRODUCT_VARIANT pv ON od.VariantID = pv.VariantID
INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
WHERE o.OrderStatus <> 'Cancelled'
GROUP BY pv.VariantID, pv.SKU, p.ProductName, pv.Size
ORDER BY TotalUnitTerjual DESC, TotalPendapatanVarian DESC
LIMIT 5;

-- Q4. Omzet penjualan per merek di atas Rp2.000.000
-- Aktor: Manajemen Eksekutif
-- INNER JOIN 5 tabel dengan COUNT(DISTINCT), SUM, GROUP BY, dan HAVING. Rata-rata harga dihitung per unit (omzet dibagi total unit), bukan rata-rata per baris.
SELECT
    b.BrandID,
    b.BrandName,
    COUNT(DISTINCT o.OrderID) AS JumlahNotaTransaksi,
    SUM(od.Quantity) AS TotalUnitTerjual,
    SUM(od.Quantity * od.ChargedPrice) / SUM(od.Quantity) AS RataRataHargaPerUnit,
    SUM(od.Quantity * od.ChargedPrice) AS TotalOmzetMerek
FROM BRAND b
INNER JOIN PRODUCT p ON b.BrandID = p.BrandID
INNER JOIN PRODUCT_VARIANT pv ON p.ProductID = pv.ProductID
INNER JOIN ORDER_DETAIL od ON pv.VariantID = od.VariantID
INNER JOIN ORDERS o ON od.OrderID = o.OrderID
WHERE o.OrderStatus <> 'Cancelled'
GROUP BY b.BrandID, b.BrandName
HAVING SUM(od.Quantity * od.ChargedPrice) > 2000000
ORDER BY TotalOmzetMerek DESC;

-- Q5. Varian produk yang belum pernah dipesan
-- Aktor: Pengelola Persediaan
-- Dua LEFT JOIN berurutan menampilkan produk dan ukuran yang tidak pernah muncul di ORDER_DETAIL (aturan R4). Berguna untuk memutuskan pengadaan atau promosi.
SELECT
    p.ProductID,
    p.ProductName,
    b.BrandName,
    COALESCE(pv.VariantID, 'Belum Ada Varian') AS VariantID,
    COALESCE(pv.SKU, '-') AS SKU,
    COALESCE(pv.Size, '-') AS Size
FROM PRODUCT p
INNER JOIN BRAND b ON p.BrandID = b.BrandID
LEFT JOIN PRODUCT_VARIANT pv ON p.ProductID = pv.ProductID
LEFT JOIN ORDER_DETAIL od ON pv.VariantID = od.VariantID
WHERE od.OrderID IS NULL
ORDER BY p.ProductID ASC, pv.VariantID ASC;

-- Q6. Kinerja pemenuhan pesanan per gerai (Ship-from-Store)
-- Aktor: Manajemen Eksekutif, Pengelola Persediaan
-- LEFT JOIN dengan COUNT, SUM, AVG, MIN, MAX. Gerai tanpa pesanan tetap tampil dengan nilai 0 (aturan R10, contoh: S05); pesanan Cancelled tidak dihitung.
SELECT
    s.StoreID,
    s.StoreName,
    s.City,
    COUNT(o.OrderID) AS JumlahPesananValid,
    COALESCE(SUM(o.TotalAmount), 0) AS TotalOmzetGerai,
    COALESCE(AVG(o.TotalAmount), 0) AS RataRataNilaiOrder,
    COALESCE(MIN(o.TotalAmount), 0) AS TransaksiTerkecil,
    COALESCE(MAX(o.TotalAmount), 0) AS TransaksiTerbesar
FROM STORE s
LEFT JOIN ORDERS o ON s.StoreID = o.StoreID AND o.OrderStatus <> 'Cancelled'
GROUP BY s.StoreID, s.StoreName, s.City
ORDER BY TotalOmzetGerai DESC;

-- Q7. Visibilitas stok lintas gerai per kategori
-- Aktor: Pengelola Persediaan, Staf Pemenuhan Pesanan
-- Memetakan saldo fisik per ukuran di setiap gerai untuk mencegah ghost inventory. StatusStok: Habis (0), Menipis (1 sampai 3), Aman (lebih dari 3).
SELECT
    c.CategoryName AS Kategori,
    p.ProductName AS NamaProduk,
    pv.SKU,
    pv.Size AS Ukuran,
    s.StoreName AS LokasiGerai,
    s.City AS Kota,
    ist.Quantity AS SaldoStokFisik,
    CASE
        WHEN ist.Quantity = 0 THEN 'Habis'
        WHEN ist.Quantity <= 3 THEN 'Menipis'
        ELSE 'Aman'
    END AS StatusStok,
    ist.UpdatedAt AS TerakhirDiperbarui
FROM INVENTORY_STOCK ist
INNER JOIN STORE s ON ist.StoreID = s.StoreID
INNER JOIN PRODUCT_VARIANT pv ON ist.VariantID = pv.VariantID
INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
INNER JOIN CATEGORY c ON p.CategoryID = c.CategoryID
ORDER BY p.ProductName ASC, CAST(pv.Size AS UNSIGNED), pv.Size ASC, ist.Quantity DESC;

-- Q8. Audit konsistensi TotalAmount terhadap rincian pesanan
-- Aktor: Manajemen Eksekutif
-- TotalAmount disimpan di ORDERS sebagai nilai turunan. Query ini membandingkannya dengan jumlah Quantity x ChargedPrice dari ORDER_DETAIL; semua baris harus Sesuai.
SELECT
    o.OrderID,
    o.OrderStatus,
    o.TotalAmount AS TotalTercatat,
    COALESCE(SUM(od.Quantity * od.ChargedPrice), 0) AS TotalDihitung,
    CASE
        WHEN o.TotalAmount = COALESCE(SUM(od.Quantity * od.ChargedPrice), 0) THEN 'Sesuai'
        ELSE 'Selisih'
    END AS StatusAudit
FROM ORDERS o
LEFT JOIN ORDER_DETAIL od ON o.OrderID = od.OrderID
GROUP BY o.OrderID, o.OrderStatus, o.TotalAmount
ORDER BY o.OrderID ASC;

-- ============================================================================
-- BAGIAN C: UJI CONSTRAINT (Tahap 7). Jalankan satu per satu; semua harus DITOLAK MySQL.
-- ============================================================================
-- C1 Duplicate PRIMARY KEY -> Error 1062 Duplicate entry 'C01' for key 'CUSTOMER.PRIMARY'
-- INSERT INTO CUSTOMER VALUES ('C01','Uji','uji@mail.com','081111111111','Alamat','x');
-- C2 UNIQUE email -> Error 1062 ... uq_customer_email
-- INSERT INTO CUSTOMER VALUES ('C91','Uji','arya@mail.com','081111111111','Alamat','x');
-- C3 FOREIGN KEY tidak valid -> Error 1452 Cannot add or update a child row (fk_product_brand)
-- INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID) VALUES ('P98','Uji',1000000,'B99','K01');
-- C4 CHECK harga negatif -> Error 3819 Check constraint 'chk_product_baseprice' is violated
-- INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID) VALUES ('P98','Uji',-50000,'B01','K01');
-- C5 ON DELETE RESTRICT -> Error 1451 Cannot delete or update a parent row (fk_orders_customer)
-- DELETE FROM CUSTOMER WHERE CustomerID = 'C01';
-- C6 UNIQUE (OrderID, VariantID) -> Error 1062 ... uq_order_variant
-- INSERT INTO ORDER_DETAIL VALUES (1001, 3, 'V01', 1, 1500000);
-- C7 CHECK pembatalan tanpa alasan -> Error 3819 ... chk_orders_cancel
-- UPDATE ORDERS SET OrderStatus = 'Cancelled', CancelReason = NULL WHERE OrderID = 1004;
-- C8 CHECK stok negatif -> Error 3819 ... chk_stock_qty
-- UPDATE INVENTORY_STOCK SET Quantity = -1 WHERE StockID = 1;
-- C9 CHECK status tidak dikenal -> Error 3819 ... chk_orders_status
-- UPDATE ORDERS SET OrderStatus = 'Hilang' WHERE OrderID = 1004;
-- C10 CHECK diskon >= 100% -> Error 3819 ... chk_product_discount
-- UPDATE PRODUCT SET DiscountPercent = 100, DiscountStart = NOW(), DiscountEnd = NOW() + INTERVAL 1 DAY WHERE ProductID = 'P01';
-- C11 CHECK periode diskon NULL -> Error 3819 ... chk_product_discount_period
-- UPDATE PRODUCT SET DiscountPercent = 10, DiscountStart = NULL, DiscountEnd = NULL WHERE ProductID = 'P01';

-- ============================================================================
-- BAGIAN D: DISKON BERJANGKA & HARGA BEKU (R9)
-- ============================================================================
-- D1. Produk yang diskonnya sedang aktif beserta harga jual efektif saat ini.
SELECT p.ProductID, p.ProductName, p.BasePrice, p.DiscountPercent,
       ROUND(p.BasePrice * (1 - p.DiscountPercent / 100), 0) AS HargaSetelahDiskon,
       p.DiscountEnd AS DiskonBerakhir
FROM PRODUCT p
WHERE p.DiscountPercent > 0 AND NOW() BETWEEN p.DiscountStart AND p.DiscountEnd
ORDER BY p.DiscountEnd ASC;

-- D2. Produk dengan diskon yang sudah hangus (masa berlaku lewat); harga jual kembali ke BasePrice.
SELECT p.ProductID, p.ProductName, p.BasePrice, p.DiscountPercent, p.DiscountEnd AS DiskonBerakhir
FROM PRODUCT p
WHERE p.DiscountPercent > 0 AND NOW() > p.DiscountEnd;

-- D3. Audit pembekuan: item pesanan yang dibayar di bawah harga dasar (bukti harga promo/diskon beku),
-- tetap tercatat walaupun diskon di katalog sudah hangus.
SELECT od.OrderID, o.OrderDate, p.ProductName, p.BasePrice AS HargaDasarKatalog,
       od.ChargedPrice AS HargaBeku, (p.BasePrice - od.ChargedPrice) AS SelisihPerUnit
FROM ORDER_DETAIL od
INNER JOIN ORDERS o ON od.OrderID = o.OrderID
INNER JOIN PRODUCT_VARIANT pv ON od.VariantID = pv.VariantID
INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
WHERE od.ChargedPrice < p.BasePrice
ORDER BY od.OrderID;

-- D4. Audit R3: pesanan tanpa satu pun item (harus 0 baris). MySQL tidak punya constraint "minimal satu anak",
-- sehingga aturan R3 dijaga oleh aplikasi (header pesanan dan rinciannya disimpan dalam satu transaksi) dan diaudit dengan query ini.
SELECT o.OrderID, o.OrderStatus, o.TotalAmount
FROM ORDERS o
LEFT JOIN ORDER_DETAIL od ON o.OrderID = od.OrderID
WHERE od.OrderID IS NULL;
