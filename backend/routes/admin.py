import secrets
from datetime import datetime
from decimal import Decimal, InvalidOperation
from flask import render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash
import pymysql

import db
from services.helpers import rupiah, load_reset_inbox, save_reset_inbox
from services.pricing import ACTIVE_DISCOUNT_SQL, EFFECTIVE_PRICE_SQL
from services.security import login_required
from queries.analytical_queries import fetch_all_reports
from queries.constraint_tests import TEST_DEFINITIONS, execute_constraint_test


def register_admin_routes(app):
    def _delete_row(sql, params, ok_msg, blocked_msg, endpoint):
        """Menjalankan DELETE; pelanggaran FOREIGN KEY ON DELETE RESTRICT (1451) ditampilkan sebagai pesan ramah."""
        try:
            affected, _ = db.execute(sql, params)
            if affected:
                flash(ok_msg, 'success')
            else:
                flash('Data tidak ditemukan atau sudah dihapus.', 'warning')
        except pymysql.IntegrityError as err:
            if err.args and err.args[0] == 1451:
                flash(blocked_msg, 'danger')
            else:
                flash('Data tidak dapat dihapus karena melanggar aturan integritas database.', 'danger')
        except Exception:
            app.logger.exception('Gagal menghapus data')
            flash('Gagal menghapus data karena kendala sistem.', 'danger')
        return redirect(url_for(endpoint))

    @app.route('/admin/dashboard')
    @login_required(role='admin')
    def admin_dashboard():
        omzet_row = db.query_one(
            "SELECT COALESCE(SUM(TotalAmount), 0) AS TotalOmzet FROM ORDERS WHERE OrderStatus <> 'Cancelled'"
        )
        total_omzet = omzet_row['TotalOmzet'] if omzet_row else Decimal('0.00')

        orders_cnt = db.query_one("SELECT COUNT(*) AS Cnt FROM ORDERS")['Cnt']
        processing_cnt = db.query_one("SELECT COUNT(*) AS Cnt FROM ORDERS WHERE OrderStatus = 'Processing'")['Cnt']
        low_stock_cnt = db.query_one("SELECT COUNT(*) AS Cnt FROM INVENTORY_STOCK WHERE Quantity <= 3")['Cnt']

        recent_orders = db.query_all("""
            SELECT o.OrderID, o.OrderDate, o.TotalAmount, o.OrderStatus,
                   c.CustomerName, s.StoreName
            FROM ORDERS o
            INNER JOIN CUSTOMER c ON o.CustomerID = c.CustomerID
            INNER JOIN STORE s ON o.StoreID = s.StoreID
            ORDER BY o.OrderID DESC
            LIMIT 5
        """)

        critical_stocks = db.query_all("""
            SELECT s.StoreName, s.City, p.ProductName, pv.SKU, pv.Size, ist.Quantity
            FROM INVENTORY_STOCK ist
            INNER JOIN STORE s ON ist.StoreID = s.StoreID
            INNER JOIN PRODUCT_VARIANT pv ON ist.VariantID = pv.VariantID
            INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
            WHERE ist.Quantity <= 3
            ORDER BY ist.Quantity ASC
            LIMIT 6
        """)

        return render_template(
            'admin/dashboard.html',
            total_omzet=total_omzet,
            total_orders=orders_cnt,
            processing_orders=processing_cnt,
            low_stock_count=low_stock_cnt,
            recent_orders=recent_orders,
            critical_stocks=critical_stocks,
            reset_inbox=load_reset_inbox()[:10]
        )

    @app.route('/admin/inbox/<req_id>/reply', methods=['POST'])
    @login_required(role='admin')
    def admin_inbox_reply(req_id):
        inbox = load_reset_inbox()
        target = next((item for item in inbox if item.get('id') == req_id), None)
        if not target:
            flash('Pesan inbox tidak ditemukan.', 'danger')
            return redirect(url_for('admin_dashboard'))

        if target.get('status') not in ('Menunggu Persetujuan Owner', 'Menunggu Tinjauan'):
            flash('Permintaan reset ini sudah diproses sebelumnya.', 'info')
            return redirect(url_for('admin_dashboard'))

        cust = db.query_one(
            'SELECT CustomerID, CustomerName, Email FROM CUSTOMER WHERE LOWER(Email) = LOWER(%s)',
            (target['email'],)
        )
        if cust:
            temp_pass = secrets.token_urlsafe(8)
            db.execute(
                'UPDATE CUSTOMER SET PasswordHash = %s WHERE CustomerID = %s',
                (generate_password_hash(temp_pass), cust['CustomerID'])
            )
            target['customer_id'] = cust['CustomerID']
            target['status'] = 'Disetujui Owner'
            target['reply'] = f"Owner menyetujui reset untuk {cust['Email']} (sandi sementara acak diterbitkan di layar Owner)."
            save_reset_inbox(inbox)
            flash(
                f"Reset disetujui untuk {cust['CustomerName']} ({cust['Email']}). "
                f"Kata sandi sementara acak: {temp_pass} — hanya ditampilkan sekali di layar Owner ini.",
                'success'
            )
        else:
            target['status'] = 'Ditolak (Email Tidak Terdaftar)'
            target['reply'] = 'Email tidak ditemukan di tabel CUSTOMER.'
            save_reset_inbox(inbox)
            flash(f"Email {target['email']} tidak ditemukan di database CUSTOMER.", 'warning')

        return redirect(url_for('admin_dashboard'))

    @app.route('/admin/inbox/<req_id>/reject', methods=['POST'])
    @login_required(role='admin')
    def admin_inbox_reject(req_id):
        inbox = load_reset_inbox()
        target = next((item for item in inbox if item.get('id') == req_id), None)
        if not target:
            flash('Pesan inbox tidak ditemukan.', 'danger')
            return redirect(url_for('admin_dashboard'))

        target['status'] = 'Ditolak Owner'
        target['reply'] = 'Permintaan reset ditolak oleh Owner karena verifikasi tidak disetujui.'
        save_reset_inbox(inbox)
        flash(f"Permintaan reset untuk {target['email']} ditolak.", 'info')
        return redirect(url_for('admin_dashboard'))

    @app.route('/admin/inbox/<req_id>/delete', methods=['POST'])
    @login_required(role='admin')
    def admin_inbox_delete(req_id):
        inbox = [item for item in load_reset_inbox() if item.get('id') != req_id]
        save_reset_inbox(inbox)
        flash('Entri inbox permintaan reset sandi dihapus.', 'info')
        return redirect(url_for('admin_dashboard'))

    @app.route('/admin/stock')
    @login_required(role='admin')
    def admin_stock():
        store_id = request.args.get('store_id', '').strip()
        cat_id = request.args.get('category_id', '').strip()

        sql = """
            SELECT ist.StockID, ist.Quantity, ist.UpdatedAt,
                   s.StoreID, s.StoreName, s.City,
                   pv.VariantID, pv.SKU, pv.Size,
                   p.ProductName, b.BrandName, c.CategoryName
            FROM INVENTORY_STOCK ist
            INNER JOIN STORE s ON ist.StoreID = s.StoreID
            INNER JOIN PRODUCT_VARIANT pv ON ist.VariantID = pv.VariantID
            INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
            INNER JOIN BRAND b ON p.BrandID = b.BrandID
            INNER JOIN CATEGORY c ON p.CategoryID = c.CategoryID
            WHERE 1=1
        """
        params = []
        if store_id:
            sql += " AND s.StoreID = %s"
            params.append(store_id)
        if cat_id:
            sql += " AND c.CategoryID = %s"
            params.append(cat_id)

        sql += " ORDER BY s.StoreID ASC, p.ProductName ASC, CAST(pv.Size AS UNSIGNED), pv.Size ASC"
        stocks = db.query_all(sql, params)

        stores = db.query_all("SELECT StoreID, StoreName, City FROM STORE ORDER BY StoreID")
        categories = db.query_all("SELECT CategoryID, CategoryName FROM CATEGORY ORDER BY CategoryName")
        all_variants = db.query_all("""
            SELECT pv.VariantID, pv.SKU, pv.Size, p.ProductName
            FROM PRODUCT_VARIANT pv
            INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
            ORDER BY p.ProductName, CAST(pv.Size AS UNSIGNED)
        """)

        return render_template(
            'admin/stock.html',
            stocks=stocks,
            stores=stores,
            categories=categories,
            all_variants=all_variants,
            selected_store=store_id,
            selected_category=cat_id
        )

    @app.route('/admin/stock/<int:stock_id>/update', methods=['POST'])
    @login_required(role='admin')
    def admin_update_stock(stock_id):
        try:
            qty = int(request.form.get('quantity', '0').strip())
        except (TypeError, ValueError):
            flash('Jumlah stok harus berupa angka bulat yang valid.', 'danger')
            return redirect(url_for('admin_stock'))

        if qty < 0:
            flash('Jumlah saldo stok fisik tidak boleh negatif (CHECK chk_stock_qty).', 'danger')
            return redirect(url_for('admin_stock'))

        try:
            db.execute("UPDATE INVENTORY_STOCK SET Quantity = %s, UpdatedAt = NOW() WHERE StockID = %s", (qty, stock_id))
            flash(f'Saldo stok #{stock_id} berhasil diperbarui menjadi {qty} unit!', 'success')
        except Exception:
            app.logger.exception('Gagal memperbarui saldo stok')
            flash('Gagal memperbarui stok karena kendala sistem.', 'danger')

        return redirect(url_for('admin_stock'))

    @app.route('/admin/stock/add', methods=['POST'])
    @login_required(role='admin')
    def admin_add_stock():
        store_id = request.form.get('store_id', '').strip()
        variant_id = request.form.get('variant_id', '').strip()

        try:
            qty = int(request.form.get('quantity', '0').strip())
        except (TypeError, ValueError):
            flash('Jumlah stok alokasi harus berupa angka bulat yang valid.', 'danger')
            return redirect(url_for('admin_stock'))

        if qty < 0:
            flash('Jumlah saldo stok tidak boleh negatif (CHECK chk_stock_qty).', 'danger')
            return redirect(url_for('admin_stock'))

        try:
            db.execute("""
                INSERT INTO INVENTORY_STOCK (StoreID, VariantID, Quantity, UpdatedAt)
                VALUES (%s, %s, %s, NOW())
                ON DUPLICATE KEY UPDATE Quantity = Quantity + %s, UpdatedAt = NOW()
            """, (store_id, variant_id, qty, qty))
            flash('Alokasi stok varian ke gerai berhasil dicatat!', 'success')
        except pymysql.IntegrityError:
            flash('Gerai atau varian yang dipilih tidak valid di database.', 'danger')
        except Exception:
            app.logger.exception('Gagal mengalokasikan stok')
            flash('Gagal mengalokasikan stok karena kendala sistem.', 'danger')

        return redirect(url_for('admin_stock'))

    @app.route('/admin/orders')
    @login_required(role='admin')
    def admin_orders():
        status_filter = request.args.get('status', '').strip()
        sql = """
            SELECT o.OrderID, o.OrderDate, o.Channel, o.OrderStatus, o.CancelReason, o.TotalAmount,
                   c.CustomerName, c.Email AS CustomerEmail,
                   s.StoreName, s.City
            FROM ORDERS o
            INNER JOIN CUSTOMER c ON o.CustomerID = c.CustomerID
            INNER JOIN STORE s ON o.StoreID = s.StoreID
        """
        params = []
        if status_filter:
            sql += " WHERE o.OrderStatus = %s"
            params.append(status_filter)

        sql += " ORDER BY o.OrderID DESC"
        orders = db.query_all(sql, params)

        return render_template('admin/orders.html', orders=orders)

    @app.route('/admin/orders/<int:order_id>/status', methods=['POST'])
    @login_required(role='admin')
    def admin_update_order_status(order_id):
        new_status = request.form.get('status', '').strip()
        cancel_reason = request.form.get('cancel_reason', '').strip()

        ALLOWED_TRANSITIONS = {
            'Processing': {'Shipped', 'Cancelled'},
            'Shipped': {'Delivered', 'Cancelled'},
            'Delivered': set(),
            'Cancelled': set(),
        }

        if new_status not in ('Processing', 'Shipped', 'Delivered', 'Cancelled'):
            flash(f"Status pesanan '{new_status}' tidak valid.", 'danger')
            return redirect(url_for('admin_orders'))

        if new_status == 'Cancelled' and not cancel_reason:
            flash('Pembatalan wajib menyertakan alasan pembatalan (chk_orders_cancel).', 'danger')
            return redirect(url_for('admin_orders'))

        try:
            with db.transaction() as cur:
                cur.execute(
                    "SELECT OrderID, OrderStatus, StoreID FROM ORDERS WHERE OrderID = %s FOR UPDATE",
                    (order_id,)
                )
                order = cur.fetchone()
                if not order:
                    raise ValueError(f'Pesanan #{order_id} tidak ditemukan.')

                current_status = order['OrderStatus']
                if new_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
                    raise ValueError(
                        f"Transisi status tidak diizinkan: pesanan berstatus '{current_status}' "
                        f"tidak dapat diubah menjadi '{new_status}'."
                    )

                if new_status == 'Cancelled':
                    cur.execute(
                        "SELECT VariantID, Quantity FROM ORDER_DETAIL WHERE OrderID = %s ORDER BY VariantID",
                        (order_id,)
                    )
                    items = cur.fetchall()
                    for it in items:
                        cur.execute(
                            "SELECT StockID FROM INVENTORY_STOCK WHERE StoreID = %s AND VariantID = %s FOR UPDATE",
                            (order['StoreID'], it['VariantID'])
                        )
                        cur.execute("""
                            UPDATE INVENTORY_STOCK
                            SET Quantity = Quantity + %s
                            WHERE StoreID = %s AND VariantID = %s
                        """, (it['Quantity'], order['StoreID'], it['VariantID']))

                    cur.execute("""
                        UPDATE ORDERS
                        SET OrderStatus = 'Cancelled', CancelReason = %s
                        WHERE OrderID = %s AND OrderStatus = %s
                    """, (cancel_reason, order_id, current_status))
                else:
                    cur.execute("""
                        UPDATE ORDERS
                        SET OrderStatus = %s
                        WHERE OrderID = %s AND OrderStatus = %s
                    """, (new_status, order_id, current_status))

            if new_status == 'Cancelled':
                flash(f'Pesanan #{order_id} berhasil dibatalkan dan stok dipulihkan.', 'info')
            else:
                flash(f'Status pesanan #{order_id} berhasil diperbarui menjadi {new_status}!', 'success')

        except ValueError as ve:
            flash(str(ve), 'warning')
        except Exception:
            app.logger.exception('Gagal memperbarui status pesanan')
            flash('Gagal memperbarui status pesanan karena kendala sistem.', 'danger')

        return redirect(url_for('admin_orders'))

    @app.route('/admin/master')
    @login_required(role='admin')
    def admin_master():
        products = db.query_all("""
            SELECT p.ProductID, p.ProductName, p.BasePrice, p.DiscountPercent, p.DiscountStart, p.DiscountEnd,
                   """ + ACTIVE_DISCOUNT_SQL + """ AS DiscountActive,
                   """ + EFFECTIVE_PRICE_SQL + """ AS EffectivePrice,
                   b.BrandName, c.CategoryName
            FROM PRODUCT p
            INNER JOIN BRAND b ON p.BrandID = b.BrandID
            INNER JOIN CATEGORY c ON p.CategoryID = c.CategoryID
            ORDER BY p.ProductID ASC
        """)
        for p in products:
            p['variants'] = db.query_all(
                "SELECT VariantID, SKU, Size FROM PRODUCT_VARIANT WHERE ProductID = %s ORDER BY CAST(Size AS UNSIGNED), Size",
                (p['ProductID'],)
            )

        stores = db.query_all("SELECT StoreID, StoreName, City, Address FROM STORE ORDER BY StoreID")
        brands = db.query_all("SELECT BrandID, BrandName FROM BRAND ORDER BY BrandID")
        categories = db.query_all("SELECT CategoryID, CategoryName FROM CATEGORY ORDER BY CategoryID")
        customers = db.query_all("SELECT CustomerID, CustomerName, Email, Phone, Address FROM CUSTOMER ORDER BY CustomerID")

        return render_template(
            'admin/master.html',
            products=products,
            stores=stores,
            brands=brands,
            categories=categories,
            customers=customers
        )

    @app.route('/admin/master/product/add', methods=['POST'])
    @login_required(role='admin')
    def admin_add_product():
        pid = request.form.get('product_id', '').strip()
        name = request.form.get('product_name', '').strip()
        raw_price = request.form.get('base_price', '0').strip()
        brand_id = request.form.get('brand_id', '').strip()
        cat_id = request.form.get('category_id', '').strip()

        try:
            price = Decimal(raw_price)
        except Exception:
            flash('Harga dasar produk harus berupa angka yang valid.', 'danger')
            return redirect(url_for('admin_master'))

        if price < 0:
            flash('Harga dasar produk tidak boleh negatif (chk_product_baseprice).', 'danger')
            return redirect(url_for('admin_master'))

        try:
            db.execute(
                "INSERT INTO PRODUCT (ProductID, ProductName, BasePrice, BrandID, CategoryID) VALUES (%s, %s, %s, %s, %s)",
                (pid, name, price, brand_id, cat_id)
            )
            flash(f"Produk master '{name}' ({pid}) berhasil ditambahkan!", 'success')
        except pymysql.IntegrityError as err:
            code = err.args[0] if err.args else 0
            if code == 1062:
                flash(f"Product ID '{pid}' sudah terdaftar di tabel PRODUCT.", 'danger')
            elif code == 1452:
                flash('Brand atau Kategori yang dipilih tidak ditemukan.', 'danger')
            else:
                flash('Data produk melanggar aturan integritas database.', 'danger')
        except Exception:
            app.logger.exception('Gagal menambahkan produk master')
            flash('Gagal menambahkan produk karena kendala sistem.', 'danger')

        return redirect(url_for('admin_master'))

    @app.route('/admin/master/variant/add', methods=['POST'])
    @login_required(role='admin')
    def admin_add_variant():
        pid = request.form.get('product_id', '').strip()
        vid = request.form.get('variant_id', '').strip()
        sku = request.form.get('sku', '').strip()
        size = request.form.get('size', '').strip()

        try:
            db.execute(
                "INSERT INTO PRODUCT_VARIANT (VariantID, SKU, Size, ProductID) VALUES (%s, %s, %s, %s)",
                (vid, sku, size, pid)
            )
            flash(f"Varian SKU '{sku}' (EU {size}) berhasil ditambahkan!", 'success')
        except pymysql.IntegrityError as err:
            code = err.args[0] if err.args else 0
            if code == 1062:
                flash(f"Variant ID '{vid}' atau kode SKU '{sku}' sudah terdaftar.", 'danger')
            elif code == 1452:
                flash(f"Produk induk '{pid}' tidak ditemukan.", 'danger')
            else:
                flash('Data varian melanggar aturan integritas database.', 'danger')
        except Exception:
            app.logger.exception('Gagal menambahkan varian produk')
            flash('Gagal menambahkan varian karena kendala sistem.', 'danger')

        return redirect(url_for('admin_master'))

    @app.route('/admin/customer/<customer_id>/reset-password', methods=['POST'])
    @login_required(role='admin')
    def admin_reset_customer_password(customer_id):
        cust = db.query_one('SELECT CustomerID, CustomerName FROM CUSTOMER WHERE CustomerID = %s', (customer_id,))
        if not cust:
            flash('Data pelanggan tidak ditemukan.', 'danger')
            return redirect(url_for('admin_master'))

        temp_pass = secrets.token_urlsafe(8)
        new_hash = generate_password_hash(temp_pass)

        try:
            db.execute('UPDATE CUSTOMER SET PasswordHash = %s WHERE CustomerID = %s', (new_hash, customer_id))
            flash(
                f"Kata sandi pelanggan '{cust['CustomerName']}' ({customer_id}) berhasil direset. "
                f"Kata sandi sementara acak: {temp_pass} (hanya ditampilkan sekali di layar Owner ini).",
                'success'
            )
        except Exception:
            app.logger.exception('Gagal mereset kata sandi pelanggan')
            flash('Gagal mereset kata sandi karena kendala sistem.', 'danger')

        return redirect(url_for('admin_master'))

    @app.route('/admin/master/product/<product_id>/price', methods=['POST'])
    @login_required(role='admin')
    def admin_update_price(product_id):
        raw_price = request.form.get('base_price', '').strip().replace(',', '.')
        try:
            price = Decimal(raw_price)
            if not price.is_finite():
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            flash('Harga baru harus berupa angka yang valid.', 'danger')
            return redirect(url_for('admin_master'))

        if price < 0 or price >= Decimal('10000000000'):
            flash('Harga baru harus antara 0 dan di bawah Rp10.000.000.000 (chk_product_baseprice).', 'danger')
            return redirect(url_for('admin_master'))

        try:
            with db.transaction() as cur:
                cur.execute("SELECT ProductName, BasePrice FROM PRODUCT WHERE ProductID = %s FOR UPDATE", (product_id,))
                row = cur.fetchone()
                if not row:
                    raise ValueError('Produk tidak ditemukan.')
                cur.execute("UPDATE PRODUCT SET BasePrice = %s WHERE ProductID = %s", (price, product_id))
                flash(
                    f"Harga '{row['ProductName']}' diubah dari {rupiah(row['BasePrice'])} menjadi {rupiah(price)}. "
                    f"Pesanan lama tetap memakai ChargedPrice beku (R9); hanya checkout berikutnya yang memakai harga baru.",
                    'success'
                )
        except ValueError as ve:
            flash(str(ve), 'warning')
        except Exception:
            app.logger.exception('Gagal mengubah harga katalog')
            flash('Gagal mengubah harga karena kendala sistem.', 'danger')
        return redirect(url_for('admin_master'))

    @app.route('/admin/master/product/<product_id>/discount', methods=['POST'])
    @login_required(role='admin')
    def admin_set_discount(product_id):
        raw_pct = request.form.get('discount_percent', '').strip().replace(',', '.')
        raw_end = request.form.get('discount_end', '').strip()
        try:
            pct = Decimal(raw_pct)
            if not pct.is_finite():
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            flash('Persentase diskon harus berupa angka yang valid.', 'danger')
            return redirect(url_for('admin_master'))

        if pct < 0 or pct >= 100:
            flash('Persentase diskon harus 0 sampai di bawah 100 (chk_product_discount). Isi 0 untuk menghapus diskon.', 'danger')
            return redirect(url_for('admin_master'))

        end_dt = None
        if pct > 0:
            try:
                end_dt = datetime.strptime(raw_end, '%Y-%m-%dT%H:%M')
            except ValueError:
                flash('Tanggal & jam berakhir diskon wajib diisi dengan format yang valid.', 'danger')
                return redirect(url_for('admin_master'))
            if end_dt <= datetime.now():
                flash('Waktu berakhir diskon harus di masa depan.', 'danger')
                return redirect(url_for('admin_master'))

        try:
            with db.transaction() as cur:
                cur.execute("SELECT ProductName, BasePrice FROM PRODUCT WHERE ProductID = %s FOR UPDATE", (product_id,))
                row = cur.fetchone()
                if not row:
                    raise ValueError('Produk tidak ditemukan.')
                if pct > 0:
                    cur.execute(
                        "UPDATE PRODUCT SET DiscountPercent = %s, DiscountStart = NOW(), DiscountEnd = %s WHERE ProductID = %s",
                        (pct, end_dt, product_id)
                    )
                    flash(
                        f"Diskon {pct.normalize():f}% untuk '{row['ProductName']}' aktif sampai {end_dt:%d-%m-%Y %H:%M}. "
                        f"Harga diskon yang sudah di-checkout tetap beku (R9) walaupun diskon nanti hangus.",
                        'success'
                    )
                else:
                    cur.execute(
                        "UPDATE PRODUCT SET DiscountPercent = 0, DiscountStart = NULL, DiscountEnd = NULL WHERE ProductID = %s",
                        (product_id,)
                    )
                    flash(
                        f"Diskon '{row['ProductName']}' dihapus; harga kembali ke harga dasar. Pesanan lama tidak berubah.",
                        'info'
                    )
        except ValueError as ve:
            flash(str(ve), 'warning')
        except Exception:
            app.logger.exception('Gagal mengatur diskon')
            flash('Gagal mengatur diskon karena kendala sistem.', 'danger')
        return redirect(url_for('admin_master'))

    @app.route('/admin/master/product/<product_id>/delete', methods=['POST'])
    @login_required(role='admin')
    def admin_delete_product(product_id):
        return _delete_row(
            "DELETE FROM PRODUCT WHERE ProductID = %s", (product_id,),
            f"Produk '{product_id}' berhasil dihapus dari katalog.",
            f"Produk '{product_id}' masih memiliki varian ukuran. Hapus varian terlebih dahulu (ON DELETE RESTRICT, fk_variant_product).",
            'admin_master'
        )

    @app.route('/admin/master/variant/<variant_id>/delete', methods=['POST'])
    @login_required(role='admin')
    def admin_delete_variant(variant_id):
        return _delete_row(
            "DELETE FROM PRODUCT_VARIANT WHERE VariantID = %s", (variant_id,),
            f"Varian '{variant_id}' berhasil dihapus.",
            f"Varian '{variant_id}' tidak dapat dihapus karena masih memiliki saldo stok gerai atau tercatat pada riwayat pesanan (ON DELETE RESTRICT).",
            'admin_master'
        )

    @app.route('/admin/customer/<customer_id>/delete', methods=['POST'])
    @login_required(role='admin')
    def admin_delete_customer(customer_id):
        return _delete_row(
            "DELETE FROM CUSTOMER WHERE CustomerID = %s", (customer_id,),
            f"Akun pelanggan '{customer_id}' berhasil dihapus.",
            f"Pelanggan '{customer_id}' memiliki riwayat pesanan sehingga tidak dapat dihapus (ON DELETE RESTRICT, fk_orders_customer). Arsip transaksi tetap terjaga.",
            'admin_master'
        )

    @app.route('/admin/stock/<int:stock_id>/delete', methods=['POST'])
    @login_required(role='admin')
    def admin_delete_stock(stock_id):
        active = db.query_one("""
            SELECT COUNT(*) AS Cnt
            FROM INVENTORY_STOCK ist
            INNER JOIN ORDERS o ON o.StoreID = ist.StoreID AND o.OrderStatus IN ('Processing', 'Shipped')
            INNER JOIN ORDER_DETAIL od ON od.OrderID = o.OrderID AND od.VariantID = ist.VariantID
            WHERE ist.StockID = %s
        """, (stock_id,))
        if active and active['Cnt'] > 0:
            flash('Baris stok tidak dapat dihapus karena masih ada pesanan aktif (Processing/Shipped) dari gerai dan varian ini.', 'danger')
            return redirect(url_for('admin_stock'))
        return _delete_row(
            "DELETE FROM INVENTORY_STOCK WHERE StockID = %s", (stock_id,),
            f"Baris stok #{stock_id} berhasil dihapus.",
            'Baris stok tidak dapat dihapus.',
            'admin_stock'
        )

    @app.route('/admin/reports')
    @login_required(role='admin')
    def admin_reports():
        report_data = fetch_all_reports()
        return render_template('admin/reports.html', **report_data)

    @app.route('/admin/testing')
    @login_required(role='admin')
    def admin_testing():
        test_results = session.get('test_results', None)
        if test_results is None:
            display_cases = [dict(t, executed=False, success=False, error_code=0, actual_message='') for t in TEST_DEFINITIONS]
        else:
            display_cases = test_results
        return render_template('admin/testing.html', test_cases=display_cases)

    @app.route('/admin/testing/run/<test_code>', methods=['POST'])
    @login_required(role='admin')
    def admin_run_single_test(test_code):
        current_results = session.get(
            'test_results',
            [dict(t, executed=False, success=False, error_code=0, actual_message='') for t in TEST_DEFINITIONS]
        )
        target_idx = next((i for i, t in enumerate(current_results) if t['code'] == test_code), None)

        if target_idx is not None:
            raw_def = next(t for t in TEST_DEFINITIONS if t['code'] == test_code)
            current_results[target_idx] = execute_constraint_test(raw_def)
            session['test_results'] = current_results
            session.modified = True
            flash(f"Pengujian {test_code} selesai dijalankan.", 'info')

        return redirect(url_for('admin_testing'))

    @app.route('/admin/testing/run-all', methods=['POST'])
    @login_required(role='admin')
    def admin_run_all_tests():
        results = [execute_constraint_test(t) for t in TEST_DEFINITIONS]
        session['test_results'] = results
        session.modified = True
        flash('Semua 11 skenario uji constraint (C1 - C11) berhasil dieksekusi!', 'success')
        return redirect(url_for('admin_testing'))