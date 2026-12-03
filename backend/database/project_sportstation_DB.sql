-- ============================================================================
-- PROYEK BASIS DATA TERINTEGRASI - SPORTS STATION (Versi Final 9 Tabel)
-- ============================================================================
-- DBMS   : MySQL 8.0.16 atau lebih baru (wajib untuk dukungan CHECK constraint)
-- Cara   : mysql -u root -p < project_sportstation_DB.sql
--          atau buka di MySQL Workbench lalu jalankan seluruh script (Ctrl+Shift+Enter).
-- Catatan: Script ini idempoten (aman dijalankan ulang: menghapus 9 tabel lalu
--          membangun ulang struktur, trigger, index, dan data awal).
--
-- Kesesuaian dengan Laporan 1 (ERD Logis, 3NF, & BCNF):
--   1. Menggunakan TEPAT 9 TABEL sesuai ERD Laporan 1:
--      CUSTOMER, STORE, BRAND, CATEGORY, PRODUCT, PRODUCT_VARIANT,
--      INVENTORY_STOCK, ORDERS, ORDER_DETAIL.
--      * Akun Owner/Admin dikelola terpusat pada level aplikasi (.env) karena
--        hanya 1 akun operasional bersama, sehingga TIDAK dibuatkan tabel DB.
--   2. Kolom CUSTOMER.PasswordHash menyimpan hash password unik per akun
--      (Werkzeug scrypt) untuk autentikasi portal pelanggan
--      (sesuai Catatan Implementasi sub-bab 3.2 & skema 3NF sub-bab 3.5 Laporan 1).
--   3. ORDERS.OrderID menggunakan AUTO_INCREMENT (mulai 1001) untuk mendukung
--      pembuatan nota pesanan baru secara real-time dari aplikasi web.
--   4. CHECK constraint pada BasePrice, DiscountPercent/periode diskon, Quantity, Channel, OrderStatus, dan
--      chk_orders_cancel (status Cancelled wajib disertai CancelReason).
--   5. Trigger (AI/AU/AD) pada ORDER_DETAIL menjaga atribut turunan
--      ORDERS.TotalAmount selalu sinkron dengan SUM(Quantity * ChargedPrice).
--   6. Index B-Tree pada ProductName, OrderDate, dan OrderStatus untuk performa.
--   7. Data uji awal: 5 pelanggan, 5 gerai, 5 merek, 4 kategori, 7 produk,
--      14 varian ukuran, 17 catatan stok gerai, 7 pesanan, 10 baris rincian.
--
-- Kredensial uji pelanggan : password123 (di-hash Werkzeug scrypt pada PasswordHash)
-- Kredensial Owner         : Dikonfigurasi via file .env (OWNER_EMAIL & OWNER_PASSWORD_HASH)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS sports_station_db
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE sports_station_db;

-- Hapus 9 tabel dalam urutan aman (child terlebih dahulu sebelum parent)
DROP TABLE IF EXISTS ORDER_DETAIL;
DROP TABLE IF EXISTS ORDERS;
DROP TABLE IF EXISTS INVENTORY_STOCK;
DROP TABLE IF EXISTS PRODUCT_VARIANT;
DROP TABLE IF EXISTS PRODUCT;
DROP TABLE IF EXISTS CATEGORY;
DROP TABLE IF EXISTS BRAND;
DROP TABLE IF EXISTS STORE;
DROP TABLE IF EXISTS CUSTOMER;

-- ---------------------------------------------------------------------------
-- 1. DEFINISI SKEMA TABEL (9 TABEL SESUAI ERD & 3NF/BCNF LAPORAN 1)
-- ---------------------------------------------------------------------------

-- 1.1 CUSTOMER: Profil pelanggan + PasswordHash (autentikasi web, hash Werkzeug scrypt)
CREATE TABLE CUSTOMER (
    CustomerID   VARCHAR(10)  NOT NULL,
    CustomerName VARCHAR(100) NOT NULL,
    Email        VARCHAR(100) NOT NULL,
    Phone        VARCHAR(20)  NOT NULL,
    Address      TEXT         NOT NULL,
    PasswordHash VARCHAR(255) NOT NULL, -- Atribut autentikasi aplikasi web (sub-bab 3.2 & 3.5 Laporan 1)
    PRIMARY KEY (CustomerID),
    CONSTRAINT uq_customer_email UNIQUE (Email)
);

-- 1.2 STORE: Master gerai fisik & titik pemenuhan pesanan (Ship-from-Store)
CREATE TABLE STORE (
    StoreID   VARCHAR(10)  NOT NULL,
    StoreName VARCHAR(100) NOT NULL,
    City      VARCHAR(50)  NOT NULL,
    Address   TEXT         NOT NULL,
    PRIMARY KEY (StoreID)
);

-- 1.3 BRAND: Master merek produk untuk mencegah redundansi nama merek
CREATE TABLE BRAND (
    BrandID   VARCHAR(10) NOT NULL,
    BrandName VARCHAR(50) NOT NULL,
    PRIMARY KEY (BrandID),
    CONSTRAINT uq_brand_name UNIQUE (BrandName)
);

-- 1.4 CATEGORY: Master kategori produk olahraga
CREATE TABLE CATEGORY (
    CategoryID   VARCHAR(10) NOT NULL,
    CategoryName VARCHAR(50) NOT NULL,
    PRIMARY KEY (CategoryID),
    CONSTRAINT uq_category_name UNIQUE (CategoryName)
);

-- 1.5 PRODUCT: Master katalog produk, harga dasar standar (BasePrice), dan diskon berjangka waktu.
-- Harga jual efektif = BasePrice dikurangi DiscountPercent selama NOW() berada di antara DiscountStart dan DiscountEnd;
-- di luar masa itu diskon dianggap hangus dan harga kembali ke BasePrice. Harga yang berlaku saat checkout
-- dibekukan ke ORDER_DETAIL.ChargedPrice (R9), sehingga pesanan lama tidak terpengaruh diskon yang sudah hangus.
CREATE TABLE PRODUCT (
    ProductID       VARCHAR(10)   NOT NULL,
    ProductName     VARCHAR(100)  NOT NULL,
    BasePrice       DECIMAL(12,2) NOT NULL,
    DiscountPercent DECIMAL(5,2)  NOT NULL DEFAULT 0.00,
    DiscountStart   DATETIME      NULL,
    DiscountEnd     DATETIME      NULL,
    BrandID         VARCHAR(10)   NOT NULL,
    CategoryID      VARCHAR(10)   NOT NULL,
    PRIMARY KEY (ProductID),
    INDEX idx_product_name (ProductName),
    CONSTRAINT chk_product_baseprice CHECK (BasePrice >= 0),
    CONSTRAINT chk_product_discount  CHECK (DiscountPercent >= 0 AND DiscountPercent < 100),
    CONSTRAINT chk_product_discount_period CHECK (DiscountPercent = 0
        OR (DiscountStart IS NOT NULL AND DiscountEnd IS NOT NULL AND DiscountEnd > DiscountStart)),
    CONSTRAINT fk_product_brand FOREIGN KEY (BrandID)
        REFERENCES BRAND(BrandID) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_product_category FOREIGN KEY (CategoryID)
        REFERENCES CATEGORY(CategoryID) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 1.6 PRODUCT_VARIANT: Varian ukuran (EU) & SKU unik tiap produk
CREATE TABLE PRODUCT_VARIANT (
    VariantID VARCHAR(10) NOT NULL,
    SKU       VARCHAR(30) NOT NULL,
    Size      VARCHAR(10) NOT NULL,
    ProductID VARCHAR(10) NOT NULL,
    PRIMARY KEY (VariantID),
    CONSTRAINT uq_variant_sku UNIQUE (SKU),
    CONSTRAINT fk_variant_product FOREIGN KEY (ProductID)
        REFERENCES PRODUCT(ProductID) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 1.7 INVENTORY_STOCK: Entitas asosiatif stok fisik per gerai & varian (anti ghost inventory)
CREATE TABLE INVENTORY_STOCK (
    StockID   INT         NOT NULL AUTO_INCREMENT,
    Quantity  INT         NOT NULL,
    UpdatedAt DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    StoreID   VARCHAR(10) NOT NULL,
    VariantID VARCHAR(10) NOT NULL,
    PRIMARY KEY (StockID),
    CONSTRAINT uq_store_variant UNIQUE (StoreID, VariantID),
    CONSTRAINT chk_stock_qty CHECK (Quantity >= 0),
    CONSTRAINT fk_stock_store FOREIGN KEY (StoreID)
        REFERENCES STORE(StoreID) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_stock_variant FOREIGN KEY (VariantID)
        REFERENCES PRODUCT_VARIANT(VariantID) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 1.8 ORDERS: Header pesanan daring yang ditautkan ke pelanggan & gerai pemenuhan
CREATE TABLE ORDERS (
    OrderID      INT           NOT NULL AUTO_INCREMENT,
    OrderDate    DATETIME      NOT NULL,
    Channel      VARCHAR(30)   NOT NULL,
    OrderStatus  VARCHAR(30)   NOT NULL,
    CancelReason VARCHAR(255)  NULL,
    TotalAmount  DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    CustomerID   VARCHAR(10)   NOT NULL,
    StoreID      VARCHAR(10)   NOT NULL,
    PRIMARY KEY (OrderID),
    INDEX idx_orders_date (OrderDate),
    INDEX idx_orders_status (OrderStatus),
    CONSTRAINT chk_orders_total   CHECK (TotalAmount >= 0),
    CONSTRAINT chk_orders_channel CHECK (Channel IN ('Online-Web', 'Online-App')),
    CONSTRAINT chk_orders_status  CHECK (OrderStatus IN ('Processing', 'Shipped', 'Delivered', 'Cancelled')),
    CONSTRAINT chk_orders_cancel  CHECK (OrderStatus <> 'Cancelled'
                                         OR (CancelReason IS NOT NULL AND CHAR_LENGTH(TRIM(CancelReason)) > 0)),
    CONSTRAINT fk_orders_customer FOREIGN KEY (CustomerID)
        REFERENCES CUSTOMER(CustomerID) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_orders_store FOREIGN KEY (StoreID)
        REFERENCES STORE(StoreID) ON UPDATE CASCADE ON DELETE RESTRICT
) AUTO_INCREMENT = 1001;

-- 1.9 ORDER_DETAIL: Entitas lemah rincian item pesanan & harga beku saat checkout (ChargedPrice)
CREATE TABLE ORDER_DETAIL (
    OrderID      INT           NOT NULL,
    LineNo       INT           NOT NULL,
    VariantID    VARCHAR(10)   NOT NULL,
    Quantity     INT           NOT NULL,
    ChargedPrice DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (OrderID, LineNo),
    CONSTRAINT uq_order_variant UNIQUE (OrderID, VariantID),
    CONSTRAINT chk_detail_qty   CHECK (Quantity > 0),
    CONSTRAINT chk_detail_price CHECK (ChargedPrice >= 0),
    CONSTRAINT fk_detail_order FOREIGN KEY (OrderID)
        REFERENCES ORDERS(OrderID) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_detail_variant FOREIGN KEY (VariantID)
        REFERENCES PRODUCT_VARIANT(VariantID) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- ---------------------------------------------------------------------------
-- 2. TRIGGER SINKRONISASI NILAI TURUNAN (ORDERS.TotalAmount)
-- Menjaga TotalAmount selalu = SUM(Quantity x ChargedPrice) dari ORDER_DETAIL
-- (sesuai Justifikasi Penyimpanan Nilai Turunan pada Sub-bab 2.2 Laporan 1).
-- ---------------------------------------------------------------------------
DELIMITER $$

CREATE TRIGGER trg_order_detail_ai AFTER INSERT ON ORDER_DETAIL
FOR EACH ROW
BEGIN
    UPDATE ORDERS
    SET TotalAmount = (SELECT COALESCE(SUM(Quantity * ChargedPrice), 0)
                       FROM ORDER_DETAIL WHERE OrderID = NEW.OrderID)
    WHERE OrderID = NEW.OrderID;
END$$

CREATE TRIGGER trg_order_detail_au AFTER UPDATE ON ORDER_DETAIL
FOR EACH ROW
BEGIN
    UPDATE ORDERS
    SET TotalAmount = (SELECT COALESCE(SUM(Quantity * ChargedPrice), 0)
                       FROM ORDER_DETAIL WHERE OrderID = NEW.OrderID)
    WHERE OrderID = NEW.OrderID;
    IF OLD.OrderID <> NEW.OrderID THEN
        UPDATE ORDERS
        SET TotalAmount = (SELECT COALESCE(SUM(Quantity * ChargedPrice), 0)
                           FROM ORDER_DETAIL WHERE OrderID = OLD.OrderID)
        WHERE OrderID = OLD.OrderID;
    END IF;
END$$

CREATE TRIGGER trg_order_detail_ad AFTER DELETE ON ORDER_DETAIL
FOR EACH ROW
BEGIN
    UPDATE ORDERS
    SET TotalAmount = (SELECT COALESCE(SUM(Quantity * ChargedPrice), 0)
                       FROM ORDER_DETAIL WHERE OrderID = OLD.OrderID)
    WHERE OrderID = OLD.OrderID;
END$$

DELIMITER ;

-- ---------------------------------------------------------------------------
-- 3. DATA SAMPEL AWAL (SESUAI DATA UJI LAPORAN 1)
-- ---------------------------------------------------------------------------
-- Kata sandi akun uji pelanggan awal di bawah ini memiliki salt & hash unik per baris
INSERT INTO CUSTOMER (CustomerID, CustomerName, Email, Phone, Address, PasswordHash) VALUES
('C01', 'Made Arya',        'arya@mail.com',     '081234567890', 'Jl. Sudirman No. 5 Denpasar',            'scrypt:32768:8:1$ajGnPBJYEPObIC8z$f1c0a85486cd94c5baf0cdfcb94c3464e7e2285249521570c121b74585291313e1d2087d59bd7f5e35fd7edceb64d0af74b3b164649b9b145bf716828cda727d'),
('C02', 'Siti Aminah',      'siti@mail.com',     '081987654321', 'Jl. Thamrin No. 12 Surabaya',            'scrypt:32768:8:1$36LQN5QO6qFP65Vf$776dba09791f2912d0304deaa4d7a734c120cac0dad4fdb8bddb3ee1cb79d903a7d53682d2b187db68243d6d90d9ba1d7b9e91ba6ca5eb0af999dc6e149d8337'),
('C03', 'Budi Santoso',     'budi.s@mail.com',   '081355667788', 'Jl. Gatot Subroto No. 45 Bandung',       'scrypt:32768:8:1$NUUYGrh0GXyypWag$8da538b7896a500e56c81f1ecf2f3fbb2611097a660325ca490cb09786de530e76f336926274f8ff73b12d741d3ca1867952a06cff4901e3430c83297333609e'),
('C04', 'Ni Luh Putu Sari', 'putusari@mail.com', '085711223344', 'Jl. Teuku Umar No. 88 Denpasar',         'scrypt:32768:8:1$qaAeI6R3hFseOCcM$c5c333dc3ae517f98d04549e462f28503548883a7ac7f5f6eff1785795479b30b5dd6c3ff4d8eb2d70f2636c78173baf62298a7334364c5457581363488c8a31'),
('C05', 'Rizky Pratama',    'rizky.p@mail.com',  '082199887766', 'Jl. Asia Afrika No. 10 Jakarta',         'scrypt:32768:8:1$0uH02pSx3COJ7nnK$0448455499774e9f39959a177e04e3885d1300280148c13b58467db40b6eac048a074336d6ce9f4dbf648cd16d710638b805be679bba5eb5835e88c8d6d3b669');

INSERT INTO STORE (StoreID, StoreName, City, Address) VALUES
('S01', 'Sports Station Grand Indonesia', 'Jakarta',  'Jl. M.H. Thamrin No. 1, Jakarta'),
('S02', 'Sports Station Tunjungan Plaza', 'Surabaya', 'Jl. Basuki Rahmat No. 8-12, Surabaya'),
('S03', 'Sports Station Beachwalk',       'Badung',   'Beachwalk Shopping Center, Jl. Pantai Kuta, Kuta, Badung, Bali'),
('S04', 'Sports Station Paris Van Java',  'Bandung',  'Jl. Sukajadi No. 131-139, Bandung'),
('S05', 'Sports Station Bali Galeria',     'Badung',   'Bali Galeria Mall, Jl. Bypass Ngurah Rai, Kuta, Badung, Bali');

INSERT INTO BRAND (BrandID, BrandName) VALUES
('B01', 'Nike'),
('B02', 'Adidas'),
('B03', 'Puma'),
('B04', 'Skechers'),
('B05', 'Reebok');

INSERT INTO CATEGORY (CategoryID, CategoryName) VALUES
('K01', 'Running'),
('K02', 'Lifestyle'),
('K03', 'Basketball'),
('K04', 'Training');

INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID) VALUES
('P01', 'Nike Air Zoom',        1800000.00, 'B01', 'K01'),
('P02', 'Adidas Ultraboost',    2400000.00, 'B02', 'K01'),
('P03', 'Puma RS-X',            1600000.00, 'B03', 'K02'),
('P04', 'Skechers Go Walk',     1100000.00, 'B04', 'K02'),
('P05', 'Adidas Samba OG',      2200000.00, 'B02', 'K02'),
('P06', 'Nike Lebron Witness',  1950000.00, 'B01', 'K03'),
('P07', 'Reebok Nano X4',       1750000.00, 'B05', 'K04');

-- Contoh diskon aktif (15%, 365 hari ke depan) pada P06 untuk demonstrasi pembekuan harga diskon (R9).
UPDATE PRODUCT
SET DiscountPercent = 15.00,
    DiscountStart = DATE_SUB(NOW(), INTERVAL 1 DAY),
    DiscountEnd   = DATE_ADD(NOW(), INTERVAL 365 DAY)
WHERE ProductID = 'P06';

INSERT INTO PRODUCT_VARIANT (VariantID, SKU, Size, ProductID) VALUES
('V01', 'NK-RN-42', '42', 'P01'),
('V02', 'AD-UB-41', '41', 'P02'),
('V03', 'PM-RS-39', '39', 'P03'),
('V04', 'AD-UB-39', '39', 'P02'),
('V05', 'AD-UB-40', '40', 'P02'),
('V06', 'AD-UB-42', '42', 'P02'),
('V07', 'AD-UB-43', '43', 'P02'),
('V08', 'NK-RN-43', '43', 'P01'),
('V09', 'AD-SB-40', '40', 'P05'),
('V10', 'NK-BB-44', '44', 'P06'),
('V11', 'SK-GW-40', '40', 'P04'),
('V12', 'SK-GW-41', '41', 'P04'),
('V13', 'RB-NX-41', '41', 'P07'),
('V14', 'RB-NX-42', '42', 'P07');

-- Saldo stok fisik terkini per gerai (sudah memperhitungkan pesanan awal)
INSERT INTO INVENTORY_STOCK (StockID, Quantity, UpdatedAt, StoreID, VariantID) VALUES
(1,  12, '2026-05-10 09:00:00', 'S01', 'V01'),
(2,   8, '2026-05-10 09:00:00', 'S01', 'V02'),
(3,  15, '2026-05-11 08:30:00', 'S02', 'V03'),
(4,   5, '2026-05-12 09:00:00', 'S01', 'V04'),
(5,   0, '2026-05-12 09:15:00', 'S01', 'V05'),
(6,   4, '2026-05-12 09:20:00', 'S02', 'V05'),
(7,   3, '2026-05-12 10:00:00', 'S03', 'V08'),
(8,   2, '2026-05-12 10:15:00', 'S01', 'V10'),
(9,   6, '2026-05-14 09:00:00', 'S04', 'V09'),
(10, 10, '2026-05-14 09:05:00', 'S04', 'V12'),
(11,  7, '2026-05-14 09:10:00', 'S04', 'V11'),
(12,  9, '2026-05-15 08:00:00', 'S01', 'V13'),
(13,  5, '2026-05-15 08:05:00', 'S03', 'V13'),
(14,  6, '2026-05-15 08:10:00', 'S02', 'V06'),
(15,  4, '2026-05-15 08:15:00', 'S03', 'V01'),
(16,  3, '2026-05-15 08:20:00', 'S04', 'V02'),
(17,  6, '2026-05-15 08:25:00', 'S01', 'V03');

INSERT INTO ORDERS (OrderID, OrderDate, Channel, OrderStatus, CancelReason, TotalAmount, CustomerID, StoreID) VALUES
(1001, '2026-05-10 14:20:00', 'Online-Web', 'Delivered',  NULL, 3900000.00, 'C01', 'S01'),
(1002, '2026-05-11 10:15:00', 'Online-Web', 'Shipped',    NULL, 1600000.00, 'C02', 'S02'),
(1003, '2026-05-12 16:45:00', 'Online-App', 'Delivered',  NULL, 3600000.00, 'C01', 'S03'),
(1004, '2026-05-13 09:30:00', 'Online-Web', 'Processing', NULL, 2400000.00, 'C03', 'S01'),
(1005, '2026-05-14 19:10:00', 'Online-App', 'Cancelled',  'Salah memilih ukuran sepatu', 1600000.00, 'C04', 'S02'),
(1006, '2026-05-15 11:05:00', 'Online-Web', 'Delivered',  NULL, 4400000.00, 'C03', 'S04'),
(1007, '2026-05-16 20:30:00', 'Online-App', 'Shipped',    NULL, 4350000.00, 'C04', 'S01');

-- ChargedPrice pada 1001 V01 (Rp1.500.000) sengaja berbeda dari BasePrice (Rp1.800.000):
-- menunjukkan pembekuan harga promo saat checkout (Aturan R9).
INSERT INTO ORDER_DETAIL (OrderID, LineNo, VariantID, Quantity, ChargedPrice) VALUES
(1001, 1, 'V01', 1, 1500000.00),
(1001, 2, 'V02', 1, 2400000.00),
(1002, 1, 'V03', 1, 1600000.00),
(1003, 1, 'V08', 2, 1800000.00),
(1004, 1, 'V02', 1, 2400000.00),
(1005, 1, 'V03', 1, 1600000.00),
(1006, 1, 'V09', 1, 2200000.00),
(1006, 2, 'V12', 2, 1100000.00),
(1007, 1, 'V10', 1, 1950000.00),
(1007, 2, 'V04', 1, 2400000.00);
