"""
verify_system.py - Verifikasi otomatis Tahap 6-8 (aplikasi <-> database) Sports Station
=========================================================================================
Menjalankan skenario nyata lewat aplikasi Flask terhadap database MySQL yang sedang aktif,
lalu MEMBERSIHKAN data ujinya (harga P01, pesanan uji, dan stok kembali seperti semula).

Prasyarat : MySQL aktif, project_sportstation_DB.sql sudah dijalankan, file .env terisi.
Cara pakai: python verify_system.py
            (sandi Owner dibaca dari variabel lingkungan OWNER_TEST_PASSWORD, atau diminta saat dijalankan)
"""
import os
import re
import getpass
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

import db
from app import app, TEST_DEFINITIONS, execute_constraint_test
from config import Config

TOKEN = 'verify-token'
client = app.test_client()
passed = failed = 0
rows = []
section = ''


def post(url, data=None):
    with client.session_transaction() as s:
        s['csrf_token'] = TOKEN
    payload = dict(data or {})
    payload['csrf_token'] = TOKEN
    return client.post(url, data=payload, follow_redirects=True)



# ---------------------------------------------------------------------------
# Metadata untuk tabel bukti pengujian (format Tahap 7): kategori cakupan rubrik, input/kondisi, hasil diharapkan, hasil aktual saat lulus.
# ---------------------------------------------------------------------------
KONEKSI, VALID, INVALID, PK, FK, CONS, CRUD, BIZ = (
    "Koneksi aplikasi dengan database", "Input data valid", "Input data tidak valid", "Primary key",
    "Foreign key", "Constraint yang digunakan", "Operasi CRUD", "Query utama dan aturan bisnis (R1-R11)")
CATEGORY_ORDER = [KONEKSI, VALID, INVALID, PK, FK, CONS, CRUD, BIZ]
META = {
    "9 tabel terdeteksi": (KONEKSI, "SHOW TABLES pada sports_station_db", "9 tabel terbentuk", "9 tabel terdeteksi"),
    "Katalog tampil (200)": (KONEKSI, "GET /customer/catalog", "Data produk dari DB tampil (HTTP 200)", "HTTP 200, data tampil"),
    "Detail produk tampil (200)": (KONEKSI, "GET /customer/product/P01", "Detail produk dan stok per gerai tampil", "HTTP 200, data tampil"),
    "Pelanggan: sandi salah ditolak": (INVALID, "Login arya@mail.com dengan sandi salah", "Ditolak", "Ditolak, kredensial tidak valid"),
    "Pelanggan: sandi benar diterima": (VALID, "Login arya@mail.com dengan sandi benar", "Diterima", "Login berhasil"),
    "Tidak ada sandi polos di kolom PasswordHash": (CONS, "Periksa seluruh baris CUSTOMER.PasswordHash", "Hanya berisi hash (scrypt/pbkdf2)", "Semua baris berupa hash"),
    "Salt unik: tidak ada dua hash yang sama": (CONS, "Bandingkan seluruh PasswordHash", "Tidak ada hash yang sama", "Semua hash berbeda"),
    "Registrasi: email tidak valid ditolak": (INVALID, "Registrasi dengan email 'bukan-email'", "Ditolak", "Ditolak, format email tidak valid"),
    "Registrasi: nomor telepon bukan angka ditolak": (INVALID, "Registrasi dengan telepon 'abc'", "Ditolak", "Ditolak, telepon harus angka"),
    "Keranjang: total kuantitas satu varian dibatasi 99": (INVALID, "Tambah V01 sebanyak 99 unit dua kali", "Total tetap 99", "Total 99, penambahan kedua ditolak"),
    "R6: ubah alamat lewat web -> kolom Address di DB berubah": (CRUD, "Profil Saya: ubah alamat pelanggan C01 (UPDATE)", "Address di DB berubah", "Address di DB berubah"),
    "R6: alamat tidak harus unik (dua pelanggan boleh beralamat sama)": (VALID, "Dua pelanggan dengan alamat yang sama", "Diterima", "Kedua pelanggan tersimpan"),
    "R7: gerai tanpa stok cukup (S01) tidak dapat dipilih": (BIZ, "Keranjang berisi V05, buka menu gerai", "S01 (stok 0) nonaktif", "S01 nonaktif"),
    "R7: gerai dengan stok cukup (S02) dipilih otomatis": (BIZ, "Keranjang berisi V05, buka menu gerai", "S02 aktif dan terpilih", "S02 terpilih otomatis"),
    "R10: gerai S05 belum menerima pesanan satu pun": (BIZ, "COUNT pesanan untuk S05", "0 pesanan", "0 pesanan"),
    "R3: tidak ada pesanan tanpa item": (BIZ, "Kueri audit pesanan tanpa ORDER_DETAIL", "0 baris", "0 baris"),
    "Harga berubah setelah keranjang dilihat -> checkout ditolak": (BIZ, "Owner menurunkan harga setelah keranjang dilihat, pelanggan checkout", "Ditolak dan diminta konfirmasi harga baru", "Ditolak, pesan harga berubah"),
    "Tidak ada pesanan baru & stok tidak terpotong": (BIZ, "Setelah checkout ditolak", "Jumlah pesanan dan stok tetap", "Tidak ada perubahan"),
    "Setelah konfirmasi harga terbaru -> pesanan terbit": (CRUD, "Checkout dengan harga terbaru (INSERT ORDERS dan ORDER_DETAIL)", "Pesanan tersimpan", "Pesanan terbit"),
    "ChargedPrice = harga yang dikonfirmasi pelanggan": (BIZ, "Bandingkan ChargedPrice dengan harga konfirmasi (R9)", "Sama", "Sama"),
    "Trigger: TotalAmount = Quantity x ChargedPrice": (BIZ, "Baca ORDERS.TotalAmount setelah checkout", "Sama dengan Quantity x ChargedPrice", "Sama"),
    "R11: stok gerai terpotong sesuai kuantitas": (BIZ, "Stok S01/V01 setelah memesan 2 unit", "Berkurang 2", "Berkurang 2"),
    "Harga katalog naik lagi -> ChargedPrice pesanan lama tetap": (BIZ, "UPDATE BasePrice setelah pesanan dibuat (R9)", "ChargedPrice lama tidak berubah", "Tidak berubah"),
    "Pesanan Processing dapat dibatalkan dengan alasan": (CRUD, "Pelanggan membatalkan pesanan dengan alasan (UPDATE)", "Status Cancelled", "Dibatalkan"),
    "Stok gerai kembali ke saldo awal": (BIZ, "Stok setelah pembatalan (R11)", "Kembali ke saldo awal", "Kembali"),
    "Keranjang menampilkan harga setelah diskon 20%": (BIZ, "Diskon 20% aktif pada P01, buka keranjang", "Harga diskon tampil", "Harga diskon tampil"),
    "Checkout dengan harga diskon berhasil": (BIZ, "Checkout memakai harga diskon", "Pesanan terbit", "Pesanan terbit"),
    "ChargedPrice pesanan tetap harga diskon setelah diskon hangus": (BIZ, "Diskon dihanguskan setelah checkout (R9)", "ChargedPrice tetap harga diskon", "Tetap harga diskon"),
    "Pesanan baru setelah diskon hangus memakai harga dasar": (BIZ, "Tambah ke keranjang setelah diskon hangus", "Harga dasar", "Harga dasar"),
    "Diskon hangus di antara keranjang dan checkout -> checkout ditolak": (BIZ, "Diskon hangus setelah keranjang dilihat, lalu checkout", "Ditolak dan diminta konfirmasi", "Ditolak"),
    "Stok kembali setelah pesanan diskon dibatalkan": (BIZ, "Batalkan pesanan berdiskon", "Stok kembali", "Stok kembali"),
    "Login Owner (.env) berhasil": (VALID, "Login Owner dengan kredensial dari .env", "Diterima", "Login Owner berhasil"),
    "UPDATE harga lewat web -> BasePrice di DB berubah": (CRUD, "Owner: Ubah Harga P01 (UPDATE)", "BasePrice di DB berubah", "Berubah"),
    "INSERT produk lewat web -> baris ada di DB": (CRUD, "Owner: tambah produk P98 (INSERT)", "Baris ada di PRODUCT", "Baris tersimpan"),
    "DELETE produk lewat web -> baris hilang dari DB": (CRUD, "Owner: hapus produk P98 (DELETE)", "Baris hilang dari PRODUCT", "Baris terhapus"),
    "Atur diskon lewat web -> kolom diskon di DB terisi": (CRUD, "Owner: Atur Diskon 10% P01 (UPDATE)", "Kolom diskon terisi", "Terisi"),
    "Diskon 100% ditolak": (INVALID, "Atur diskon 100%", "Ditolak", "Ditolak, harus di bawah 100"),
    "Akhir diskon di masa lalu ditolak": (INVALID, "Atur diskon dengan waktu berakhir di masa lalu", "Ditolak", "Ditolak"),
    "Diskon 0 menghapus diskon di DB": (CRUD, "Atur diskon 0 (UPDATE)", "Kolom diskon kembali kosong", "Kosong"),
    "Nama produk bertanda petik: dialog konfirmasi aman (tidak memutus JavaScript)": (VALID, "Produk bernama Nike 'Dawn'", "Dialog hapus tetap valid", "Dialog valid"),
    "DELETE pelanggan berpesanan ditolak (RESTRICT)": (FK, "Owner: hapus pelanggan C01 yang punya pesanan", "Ditolak (ON DELETE RESTRICT)", "Ditolak oleh FOREIGN KEY"),
}

def post_as(cl, url, data=None):
    with cl.session_transaction() as s_:
        s_['csrf_token'] = TOKEN
    payload = dict(data or {})
    payload['csrf_token'] = TOKEN
    return cl.post(url, data=payload, follow_redirects=True)


def check(label, condition, detail='', cat=None, inp=None, exp=None, act=None):
    global passed, failed
    m = META.get(label)
    if m:
        cat, inp, exp, act_ok = m
        act = act or act_ok
    cat = cat or KONEKSI
    rows.append({
        'cat': cat, 'name': label, 'inp': inp or section, 'exp': exp or label,
        'act': (act or 'Sesuai harapan') if condition else f'Tidak sesuai {detail}'.strip(),
        'ok': bool(condition)})
    if condition:
        passed += 1
        print(f"  [LULUS] {label}")
    else:
        failed += 1
        print(f"  [GAGAL] {label} {detail}")


def stock(store, variant):
    return db.query_one("SELECT Quantity FROM INVENTORY_STOCK WHERE StoreID=%s AND VariantID=%s", (store, variant))['Quantity']


def price(pid):
    return Decimal(str(db.query_one("SELECT BasePrice FROM PRODUCT WHERE ProductID=%s", (pid,))['BasePrice']))


owner_pw = os.environ.get('OWNER_TEST_PASSWORD') or getpass.getpass('Sandi Owner (dari .env): ')
orig_price = price('P01')
ORIG_C01_ADDRESS = db.query_one("SELECT Address FROM CUSTOMER WHERE CustomerID='C01'")['Address']
orig_stock = stock('S01', 'V01')
max_order_before = db.query_one("SELECT COALESCE(MAX(OrderID), 0) AS m FROM ORDERS")['m']

try:
    section = "1. Koneksi aplikasi - database & halaman publik"; print("\n1. Koneksi aplikasi - database & halaman publik")
    check("9 tabel terdeteksi", len(db.query_all("SHOW TABLES")) == 9)
    check("Katalog tampil (200)", client.get('/customer/catalog').status_code == 200)
    check("Detail produk tampil (200)", client.get('/customer/product/P01').status_code == 200)

    section = "2. Autentikasi (hash sandi)"; print("\n2. Autentikasi (hash sandi)")
    r = post('/login/customer', {'email': 'arya@mail.com', 'password': 'salah'})
    check("Pelanggan: sandi salah ditolak", 'tidak valid' in r.get_data(as_text=True))
    r = post('/login/customer', {'email': 'arya@mail.com', 'password': 'password123'})
    check("Pelanggan: sandi benar diterima", 'Selamat datang' in r.get_data(as_text=True))
    hashes = [x['PasswordHash'] for x in db.query_all("SELECT PasswordHash FROM CUSTOMER")]
    check("Tidak ada sandi polos di kolom PasswordHash", all(h.startswith(('scrypt:', 'pbkdf2:')) for h in hashes))
    check("Salt unik: tidak ada dua hash yang sama", len(set(hashes)) == len(hashes))

    section = "2b. Validasi input"; print("\n2b. Validasi input")
    anon = app.test_client()
    r = post_as(anon, '/register', {'customer_name': 'Uji', 'email': 'bukan-email', 'phone': '08123456789', 'address': 'x', 'password': '123456'})
    check("Registrasi: email tidak valid ditolak", 'Format alamat email tidak valid' in r.get_data(as_text=True))
    r = post_as(anon, '/register', {'customer_name': 'Uji', 'email': 'uji.valid@mail.com', 'phone': 'abc', 'address': 'x', 'password': '123456'})
    check("Registrasi: nomor telepon bukan angka ditolak", 'Nomor telepon harus berupa angka' in r.get_data(as_text=True))
    for _ in range(2):
        post('/customer/cart/add', {'variant_id': 'V01', 'product_id': 'P01', 'quantity': '99'})
    with client.session_transaction() as sess:
        check("Keranjang: total kuantitas satu varian dibatasi 99", sess['cart'][0]['quantity'] == 99)
    post('/customer/cart/clear')

    section = "2c. Aturan bisnis R6, R7, R10"; print("\n2c. Aturan bisnis R6, R7, R10")
    post('/customer/profile', {'customer_name': 'Made Arya', 'phone': '081234567890', 'address': 'Jl. Uji Alamat Bebas No. 1'})
    row = db.query_one("SELECT Address FROM CUSTOMER WHERE CustomerID='C01'")
    check("R6: ubah alamat lewat web -> kolom Address di DB berubah", row['Address'] == 'Jl. Uji Alamat Bebas No. 1')
    orig_addr = db.query_one("SELECT Address FROM CUSTOMER WHERE CustomerID='C02'")['Address']
    post('/customer/profile', {'customer_name': 'Made Arya', 'phone': '081234567890', 'address': orig_addr})
    check("R6: alamat tidak harus unik (dua pelanggan boleh beralamat sama)",
          db.query_one("SELECT COUNT(*) AS n FROM CUSTOMER WHERE Address=%s", (orig_addr,))['n'] == 2)
    post('/customer/cart/add', {'variant_id': 'V05', 'product_id': 'P02', 'quantity': '1'})
    cart_html = client.get('/customer/cart').get_data(as_text=True)
    s01 = re.search(r'<option value="S01"([^>]*)>', cart_html).group(1)
    s02 = re.search(r'<option value="S02"([^>]*)>', cart_html).group(1)
    check("R7: gerai tanpa stok cukup (S01) tidak dapat dipilih", 'disabled' in s01)
    check("R7: gerai dengan stok cukup (S02) dipilih otomatis", 'disabled' not in s02 and 'selected' in s02)
    post('/customer/cart/clear')
    check("R10: gerai S05 belum menerima pesanan satu pun",
          db.query_one("SELECT COUNT(*) AS n FROM ORDERS WHERE StoreID='S05'")['n'] == 0)
    check("R3: tidak ada pesanan tanpa item",
          db.query_one("SELECT COUNT(*) AS n FROM ORDERS o LEFT JOIN ORDER_DETAIL od ON o.OrderID=od.OrderID WHERE od.OrderID IS NULL")['n'] == 0)

    section = "3. R9 - harga beku & konfirmasi harga saat checkout"; print("\n3. R9 - harga beku & konfirmasi harga saat checkout")
    post('/customer/cart/add', {'variant_id': 'V01', 'product_id': 'P01', 'quantity': '2'})
    shown = price('P01')
    db.execute("UPDATE PRODUCT SET BasePrice = %s WHERE ProductID='P01'", (shown - Decimal('300000'),))  # Owner memberi diskon
    r = post('/customer/checkout', {'store_id': 'S01', 'channel': 'Online-Web', 'price_V01': str(shown)})
    check("Harga berubah setelah keranjang dilihat -> checkout ditolak", 'berubah dari' in r.get_data(as_text=True))
    check("Tidak ada pesanan baru & stok tidak terpotong",
          db.query_one("SELECT COALESCE(MAX(OrderID),0) AS m FROM ORDERS")['m'] == max_order_before and stock('S01', 'V01') == orig_stock)
    new_price = price('P01')
    r = post('/customer/checkout', {'store_id': 'S01', 'channel': 'Online-Web', 'price_V01': str(new_price)})
    check("Setelah konfirmasi harga terbaru -> pesanan terbit", 'berhasil diterbitkan' in r.get_data(as_text=True))
    order_id = db.query_one("SELECT MAX(OrderID) AS m FROM ORDERS")['m']
    line = db.query_one("SELECT Quantity, ChargedPrice FROM ORDER_DETAIL WHERE OrderID=%s", (order_id,))
    check("ChargedPrice = harga yang dikonfirmasi pelanggan", Decimal(str(line['ChargedPrice'])) == new_price)
    total = Decimal(str(db.query_one("SELECT TotalAmount FROM ORDERS WHERE OrderID=%s", (order_id,))['TotalAmount']))
    check("Trigger: TotalAmount = Quantity x ChargedPrice", total == new_price * line['Quantity'])
    check("R11: stok gerai terpotong sesuai kuantitas", stock('S01', 'V01') == orig_stock - 2)
    db.execute("UPDATE PRODUCT SET BasePrice = %s WHERE ProductID='P01'", (new_price + Decimal('999000'),))
    after = Decimal(str(db.query_one("SELECT ChargedPrice FROM ORDER_DETAIL WHERE OrderID=%s", (order_id,))['ChargedPrice']))
    check("Harga katalog naik lagi -> ChargedPrice pesanan lama tetap", after == new_price)

    section = "4. Pembatalan pesanan (R11 - stok dikembalikan)"; print("\n4. Pembatalan pesanan (R11 - stok dikembalikan)")
    r = post(f'/customer/orders/{order_id}/cancel', {'cancel_reason': 'uji otomatis'})
    check("Pesanan Processing dapat dibatalkan dengan alasan", 'berhasil dibatalkan' in r.get_data(as_text=True))
    check("Stok gerai kembali ke saldo awal", stock('S01', 'V01') == orig_stock)


    section = "4b. Diskon berjangka: harga diskon dibekukan, diskon hangus tidak mengubah pesanan lama (R9)"; print("\n4b. Diskon berjangka: harga diskon dibekukan, diskon hangus tidak mengubah pesanan lama (R9)")
    base = price('P01')
    expected = (base * Decimal('0.80')).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    db.execute("UPDATE PRODUCT SET DiscountPercent=20, DiscountStart=DATE_SUB(NOW(), INTERVAL 1 HOUR), "
               "DiscountEnd=DATE_ADD(NOW(), INTERVAL 1 DAY) WHERE ProductID='P01'")
    post('/customer/cart/add', {'variant_id': 'V01', 'product_id': 'P01', 'quantity': '1'})
    cart_html = client.get('/customer/cart').get_data(as_text=True)
    check("Keranjang menampilkan harga setelah diskon 20%", f'name="price_V01" value="{expected}"' in cart_html)
    r = post('/customer/checkout', {'store_id': 'S01', 'channel': 'Online-Web', 'price_V01': str(expected)})
    check("Checkout dengan harga diskon berhasil", 'berhasil diterbitkan' in r.get_data(as_text=True))
    disc_order = db.query_one("SELECT MAX(OrderID) AS m FROM ORDERS")['m']
    db.execute("UPDATE PRODUCT SET DiscountStart=DATE_SUB(NOW(), INTERVAL 2 DAY), DiscountEnd=DATE_SUB(NOW(), INTERVAL 1 HOUR) WHERE ProductID='P01'")  # diskon hangus
    frozen = Decimal(str(db.query_one("SELECT ChargedPrice FROM ORDER_DETAIL WHERE OrderID=%s", (disc_order,))['ChargedPrice']))
    check("ChargedPrice pesanan tetap harga diskon setelah diskon hangus", frozen == expected)
    post('/customer/cart/add', {'variant_id': 'V01', 'product_id': 'P01', 'quantity': '1'})
    cart_html = client.get('/customer/cart').get_data(as_text=True)
    check("Pesanan baru setelah diskon hangus memakai harga dasar", f'name="price_V01" value="{base}"' in cart_html)
    post('/customer/cart/clear')
    db.execute("UPDATE PRODUCT SET DiscountStart=DATE_SUB(NOW(), INTERVAL 1 HOUR), DiscountEnd=DATE_ADD(NOW(), INTERVAL 1 HOUR) WHERE ProductID='P01'")
    post('/customer/cart/add', {'variant_id': 'V01', 'product_id': 'P01', 'quantity': '1'})
    db.execute("UPDATE PRODUCT SET DiscountStart=DATE_SUB(NOW(), INTERVAL 2 DAY), DiscountEnd=DATE_SUB(NOW(), INTERVAL 1 HOUR) WHERE ProductID='P01'")
    r = post('/customer/checkout', {'store_id': 'S01', 'channel': 'Online-Web', 'price_V01': str(expected)})
    check("Diskon hangus di antara keranjang dan checkout -> checkout ditolak", 'berubah dari' in r.get_data(as_text=True))
    post('/customer/cart/clear')
    post(f'/customer/orders/{disc_order}/cancel', {'cancel_reason': 'uji diskon otomatis'})
    check("Stok kembali setelah pesanan diskon dibatalkan", stock('S01', 'V01') == orig_stock)

    section = "5. Portal Owner - perubahan web tercermin di database"; print("\n5. Portal Owner - perubahan web tercermin di database")
    r = post('/login/admin', {'email': Config.OWNER_EMAIL, 'password': owner_pw})
    check("Login Owner (.env) berhasil", 'Login Owner berhasil' in r.get_data(as_text=True))
    for route in ['/admin/dashboard', '/admin/stock', '/admin/orders', '/admin/master', '/admin/reports', '/admin/testing']:
        check(f"GET {route} (200)", client.get(route).status_code == 200, cat=KONEKSI,
              inp=f"GET {route} sebagai Owner", exp="Halaman tampil dari DB tanpa galat", act="HTTP 200")
    post('/admin/master/product/P01/price', {'base_price': str(orig_price)})
    check("UPDATE harga lewat web -> BasePrice di DB berubah", price('P01') == orig_price)
    post('/admin/master/product/add', {'product_id': 'P98', 'product_name': 'Uji Web', 'base_price': '100000', 'brand_id': 'B01', 'category_id': 'K01'})
    check("INSERT produk lewat web -> baris ada di DB", db.query_one("SELECT 1 AS x FROM PRODUCT WHERE ProductID='P98'") is not None)
    post('/admin/master/product/P98/delete')
    check("DELETE produk lewat web -> baris hilang dari DB", db.query_one("SELECT 1 AS x FROM PRODUCT WHERE ProductID='P98'") is None)
    future = (datetime.now() + timedelta(days=2)).strftime('%Y-%m-%dT%H:%M')
    post('/admin/master/product/P01/discount', {'discount_percent': '10', 'discount_end': future})
    d = db.query_one("SELECT DiscountPercent, DiscountEnd FROM PRODUCT WHERE ProductID='P01'")
    check("Atur diskon lewat web -> kolom diskon di DB terisi", d['DiscountPercent'] == Decimal('10.00') and d['DiscountEnd'] is not None)
    r = post('/admin/master/product/P01/discount', {'discount_percent': '100', 'discount_end': future})
    check("Diskon 100% ditolak", 'harus 0 sampai di bawah 100' in r.get_data(as_text=True))
    r = post('/admin/master/product/P01/discount', {'discount_percent': '10', 'discount_end': '2020-01-01T00:00'})
    check("Akhir diskon di masa lalu ditolak", 'masa depan' in r.get_data(as_text=True))
    post('/admin/master/product/P01/discount', {'discount_percent': '0', 'discount_end': ''})
    check("Diskon 0 menghapus diskon di DB", db.query_one("SELECT DiscountPercent AS d, DiscountEnd AS e FROM PRODUCT WHERE ProductID='P01'") == {'d': Decimal('0.00'), 'e': None})
    post('/admin/master/product/add', {'product_id': 'P97', 'product_name': "Nike 'Dawn'", 'base_price': '100000', 'brand_id': 'B01', 'category_id': 'K01'})
    master_html = client.get('/admin/master').get_data(as_text=True)
    check("Nama produk bertanda petik: dialog konfirmasi aman (tidak memutus JavaScript)", "Hapus produk Nike \\u0027Dawn\\u0027?" in master_html)
    post('/admin/master/product/P97/delete')
    r = post('/admin/customer/C01/delete')
    check("DELETE pelanggan berpesanan ditolak (RESTRICT)", 'RESTRICT' in r.get_data(as_text=True))

    section = "6. Uji constraint C1-C11 (Tahap 7)"; print("\n6. Uji constraint C1-C11 (Tahap 7)")
    for t in TEST_DEFINITIONS:
        res = execute_constraint_test(t)
        cat = PK if t['code'] == 'C1' else FK if t['code'] in ('C3', 'C5') else CONS
        check(f"{t['code']} {t['name']}", res['success'], res['actual_message'], cat=cat,
              inp=t['sql'], exp=t['expected'], act=res['actual_message'])
finally:
    # Pembersihan: kembalikan data ke kondisi awal
    db.execute("UPDATE CUSTOMER SET Address = %s WHERE CustomerID = 'C01'", (ORIG_C01_ADDRESS,))
    db.execute("UPDATE PRODUCT SET BasePrice = %s, DiscountPercent = 0, DiscountStart = NULL, DiscountEnd = NULL WHERE ProductID='P01'", (orig_price,))
    db.execute("DELETE FROM ORDERS WHERE OrderID > %s", (max_order_before,))
    db.execute("ALTER TABLE ORDERS AUTO_INCREMENT = %s", (max_order_before + 1,))

print(f"\nHasil: {passed} lulus, {failed} gagal.")

# Tabel bukti pengujian (format Tahap 7 pada file assignment) untuk Laporan II, dikelompokkan menurut cakupan rubrik
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hasil_pengujian.md')
esc = lambda x: str(x).replace('|', '\\|').replace('\n', ' ')
with open(out, 'w', encoding='utf-8') as f:
    f.write(f"# Hasil Pengujian Otomatis (verify_system.py)\n\nDijalankan: {datetime.now():%Y-%m-%d %H:%M:%S} | Lulus: {passed} | Gagal: {failed}\n")
    n = 0
    for cat in CATEGORY_ORDER:
        group = [r for r in rows if r['cat'] == cat]
        if not group:
            continue
        f.write(f"\n## {cat}\n\n| No | Pengujian | Input/Kondisi | Hasil yang Diharapkan | Hasil Aktual | Status |\n|----|-----------|---------------|-----------------------|--------------|--------|\n")
        for r in group:
            n += 1
            f.write(f"| {n} | {esc(r['name'])} | {esc(r['inp'])} | {esc(r['exp'])} | {esc(r['act'])} | {'Berhasil' if r['ok'] else 'Gagal'} |\n")
print(f"Tabel bukti pengujian disimpan di: {out}")
raise SystemExit(1 if failed else 0)
