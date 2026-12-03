import db


def fetch_all_reports():
    """Mengeksekusi 8 kueri analitis (Q1 - Q8) untuk halaman /admin/reports."""
    # Q1: Riwayat Transaksi & Audit Harga Beku
    q1_data = db.query_all("""
        SELECT
            o.OrderID, o.OrderDate, c.CustomerID, c.CustomerName, o.OrderStatus,
            COALESCE(o.CancelReason, '-') AS AlasanBatal,
            pv.SKU, p.ProductName, p.BasePrice AS HargaKatalogSaatIni,
            od.ChargedPrice AS HargaBekuSaatCheckout, od.Quantity,
            (od.Quantity * od.ChargedPrice) AS SubtotalItem
        FROM CUSTOMER c
        INNER JOIN ORDERS o ON c.CustomerID = o.CustomerID
        INNER JOIN ORDER_DETAIL od ON o.OrderID = od.OrderID
        INNER JOIN PRODUCT_VARIANT pv ON od.VariantID = pv.VariantID
        INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
        ORDER BY o.OrderID ASC, od.LineNo ASC
    """)

    # Q2: Pelanggan Terdaftar Belum Pernah Berbelanja
    q2_data = db.query_all("""
        SELECT c.CustomerID, c.CustomerName, c.Email, c.Phone, c.Address
        FROM CUSTOMER c
        LEFT JOIN ORDERS o ON c.CustomerID = o.CustomerID
        WHERE o.OrderID IS NULL
        ORDER BY c.CustomerID
    """)

    # Q3: Top 5 Varian Produk Paling Banyak Terjual
    q3_data = db.query_all("""
        SELECT pv.VariantID, pv.SKU, p.ProductName, pv.Size,
               SUM(od.Quantity) AS TotalUnitTerjual,
               SUM(od.Quantity * od.ChargedPrice) AS TotalPendapatanVarian
        FROM ORDER_DETAIL od
        INNER JOIN ORDERS o ON od.OrderID = o.OrderID
        INNER JOIN PRODUCT_VARIANT pv ON od.VariantID = pv.VariantID
        INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
        WHERE o.OrderStatus <> 'Cancelled'
        GROUP BY pv.VariantID, pv.SKU, p.ProductName, pv.Size
        ORDER BY TotalUnitTerjual DESC, TotalPendapatanVarian DESC
        LIMIT 5
    """)

    # Q4: Omzet Penjualan per Merek di Atas Rp2.000.000
    q4_data = db.query_all("""
        SELECT b.BrandID, b.BrandName,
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
        ORDER BY TotalOmzetMerek DESC
    """)

    # Q5: Varian Produk yang Belum Pernah Dipesan
    q5_data = db.query_all("""
        SELECT p.ProductID, p.ProductName, b.BrandName,
               COALESCE(pv.VariantID, 'Belum Ada Varian') AS VariantID,
               COALESCE(pv.SKU, '-') AS SKU,
               COALESCE(pv.Size, '-') AS Size
        FROM PRODUCT p
        INNER JOIN BRAND b ON p.BrandID = b.BrandID
        LEFT JOIN PRODUCT_VARIANT pv ON p.ProductID = pv.ProductID
        LEFT JOIN ORDER_DETAIL od ON pv.VariantID = od.VariantID
        WHERE od.OrderID IS NULL
        ORDER BY p.ProductID ASC, pv.VariantID ASC
    """)

    # Q6: Kinerja Pemenuhan Pesanan per Gerai (Ship-from-Store)
    q6_data = db.query_all("""
        SELECT s.StoreID, s.StoreName, s.City,
               COUNT(o.OrderID) AS JumlahPesananValid,
               COALESCE(SUM(o.TotalAmount), 0) AS TotalOmzetGerai,
               COALESCE(AVG(o.TotalAmount), 0) AS RataRataNilaiOrder,
               COALESCE(MIN(o.TotalAmount), 0) AS TransaksiTerkecil,
               COALESCE(MAX(o.TotalAmount), 0) AS TransaksiTerbesar
        FROM STORE s
        LEFT JOIN ORDERS o ON s.StoreID = o.StoreID AND o.OrderStatus <> 'Cancelled'
        GROUP BY s.StoreID, s.StoreName, s.City
        ORDER BY TotalOmzetGerai DESC
    """)

    # Q7: Visibilitas Stok Lintas Gerai per Kategori
    q7_data = db.query_all("""
        SELECT c.CategoryName AS Kategori, p.ProductName AS NamaProduk, pv.SKU, pv.Size AS Ukuran,
               s.StoreName AS LokasiGerai, s.City AS Kota, ist.Quantity AS SaldoStokFisik,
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
        ORDER BY p.ProductName ASC, CAST(pv.Size AS UNSIGNED), pv.Size ASC, ist.Quantity DESC
    """)

    # Q8: Audit Konsistensi TotalAmount terhadap Rincian Pesanan
    q8_data = db.query_all("""
        SELECT o.OrderID, o.OrderStatus, o.TotalAmount AS TotalTercatat,
               COALESCE(SUM(od.Quantity * od.ChargedPrice), 0) AS TotalDihitung,
               CASE
                   WHEN o.TotalAmount = COALESCE(SUM(od.Quantity * od.ChargedPrice), 0) THEN 'Sesuai'
                   ELSE 'Selisih'
               END AS StatusAudit
        FROM ORDERS o
        LEFT JOIN ORDER_DETAIL od ON o.OrderID = od.OrderID
        GROUP BY o.OrderID, o.OrderStatus, o.TotalAmount
        ORDER BY o.OrderID ASC
    """)

    return {
        'q1_data': q1_data,
        'q2_data': q2_data,
        'q3_data': q3_data,
        'q4_data': q4_data,
        'q5_data': q5_data,
        'q6_data': q6_data,
        'q7_data': q7_data,
        'q8_data': q8_data,
    }