import pymysql
import db

TEST_DEFINITIONS = [
    {
        'code': 'C1',
        'name': 'Duplicate Primary Key',
        'target_table': 'CUSTOMER (CustomerID)',
        'description': "Mencoba memasukkan CustomerID 'C01' yang sudah ada di basis data.",
        'sql': "INSERT INTO CUSTOMER VALUES ('C01','Uji','uji@mail.com','08111','Alamat','x')",
        'expected': 'Error 1062 (Duplicate entry C01)'
    },
    {
        'code': 'C2',
        'name': 'UNIQUE Constraint Email',
        'target_table': 'CUSTOMER (Email)',
        'description': "Mencoba memasukkan email yang sudah dipakai pelanggan lain (arya@mail.com).",
        'sql': "INSERT INTO CUSTOMER VALUES ('C91','Uji','arya@mail.com','08111','Alamat','x')",
        'expected': 'Error 1062 (uq_customer_email)'
    },
    {
        'code': 'C3',
        'name': 'Foreign Key Tidak Valid',
        'target_table': 'PRODUCT (BrandID)',
        'description': "Mencoba memasukkan produk dengan BrandID 'B99' yang tidak ada di tabel BRAND.",
        'sql': "INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID) VALUES ('P98','Uji',1000000,'B99','K01')",
        'expected': 'Error 1452 (Cannot add child row: fk_product_brand)'
    },
    {
        'code': 'C4',
        'name': 'CHECK Constraint Harga Negatif',
        'target_table': 'PRODUCT (BasePrice)',
        'description': "Mencoba memasukkan harga dasar negatif (Rp -50.000).",
        'sql': "INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID) VALUES ('P98','Uji',-50000,'B01','K01')",
        'expected': 'Error 3819 (chk_product_baseprice violated)'
    },
    {
        'code': 'C5',
        'name': 'ON DELETE RESTRICT',
        'target_table': 'CUSTOMER (CustomerID terikat ORDERS)',
        'description': "Mencoba menghapus pelanggan 'C01' yang memiliki riwayat pesanan aktif.",
        'sql': "DELETE FROM CUSTOMER WHERE CustomerID = 'C01'",
        'expected': 'Error 1451 (Cannot delete parent row: fk_orders_customer)'
    },
    {
        'code': 'C6',
        'name': 'UNIQUE (OrderID, VariantID)',
        'target_table': 'ORDER_DETAIL (Aturan R5)',
        'description': "Mencoba memasukkan varian V01 dua kali pada satu nota pesanan yang sama (1001).",
        'sql': "INSERT INTO ORDER_DETAIL VALUES (1001, 3, 'V01', 1, 1500000)",
        'expected': 'Error 1062 (uq_order_variant)'
    },
    {
        'code': 'C7',
        'name': 'CHECK Pembatalan Tanpa Alasan',
        'target_table': 'ORDERS (chk_orders_cancel)',
        'description': "Mengubah status pesanan menjadi Cancelled dengan CancelReason = NULL.",
        'sql': "UPDATE ORDERS SET OrderStatus = 'Cancelled', CancelReason = NULL WHERE OrderID = 1004",
        'expected': 'Error 3819 (chk_orders_cancel violated)'
    },
    {
        'code': 'C8',
        'name': 'CHECK Stok Fisik Negatif',
        'target_table': 'INVENTORY_STOCK (Quantity)',
        'description': "Mencoba mengubah saldo stok gerai menjadi nilai negatif (-1).",
        'sql': "UPDATE INVENTORY_STOCK SET Quantity = -1 WHERE StockID = 1",
        'expected': 'Error 3819 (chk_stock_qty violated)'
    },
    {
        'code': 'C9',
        'name': 'CHECK Status Pesanan Invalid',
        'target_table': 'ORDERS (OrderStatus)',
        'description': "Mencoba mengubah status pesanan menjadi 'Hilang' di luar domain yang valid.",
        'sql': "UPDATE ORDERS SET OrderStatus = 'Hilang' WHERE OrderID = 1004",
        'expected': 'Error 3819 (chk_orders_status violated)'
    },
    {
        'code': 'C10',
        'name': 'CHECK Persentase Diskon >= 100%',
        'target_table': 'PRODUCT (chk_product_discount)',
        'description': "Mencoba mengatur persentase diskon 100% pada produk 'P01' di luar batas 0 sampai < 100.",
        'sql': "UPDATE PRODUCT SET DiscountPercent = 100, DiscountStart = NOW(), DiscountEnd = NOW() + INTERVAL 1 DAY WHERE ProductID = 'P01'",
        'expected': 'Error 3819 (chk_product_discount violated)'
    },
    {
        'code': 'C11',
        'name': 'CHECK Diskon Tanpa Periode Berlaku',
        'target_table': 'PRODUCT (chk_product_discount_period)',
        'description': "Mencoba mengatur diskon 10% pada produk 'P01' tanpa mengisi DiscountStart dan DiscountEnd.",
        'sql': "UPDATE PRODUCT SET DiscountPercent = 10, DiscountStart = NULL, DiscountEnd = NULL WHERE ProductID = 'P01'",
        'expected': 'Error 3819 (chk_product_discount_period violated)'
    }
]


def execute_constraint_test(test_dict):
    conn = db.get_connection()
    result = dict(test_dict)
    result['executed'] = True
    try:
        with conn.cursor() as cur:
            cur.execute(test_dict['sql'])
            conn.commit()
            result['success'] = False
            result['error_code'] = 0
            result['actual_message'] = "Kueri berhasil dijalankan tanpa ditolak oleh DBMS (Gagal)."
    except pymysql.MySQLError as err:
        conn.rollback()
        result['success'] = True
        result['error_code'] = err.args[0]
        result['actual_message'] = f"Ditolak DBMS: [{err.args[0]}] {err.args[1]}"
    finally:
        conn.close()
    return result