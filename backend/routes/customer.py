import re
from decimal import Decimal, InvalidOperation
from flask import render_template, request, redirect, url_for, session, flash, jsonify

import db
from services.helpers import rupiah
from services.pricing import ACTIVE_DISCOUNT_SQL, EFFECTIVE_PRICE_SQL
from services.security import login_required


def register_customer_routes(app):
    @app.route('/customer/catalog')
    def customer_catalog():
        query = request.args.get('q', '').strip()
        brand_id = request.args.get('brand', '').strip()
        category_id = request.args.get('category', '').strip()

        sql = """
            SELECT p.ProductID, p.ProductName, p.BasePrice, p.DiscountPercent,
                   """ + ACTIVE_DISCOUNT_SQL + """ AS DiscountActive,
                   """ + EFFECTIVE_PRICE_SQL + """ AS EffectivePrice,
                   p.DiscountEnd, b.BrandName, c.CategoryName
            FROM PRODUCT p
            INNER JOIN BRAND b ON p.BrandID = b.BrandID
            INNER JOIN CATEGORY c ON p.CategoryID = c.CategoryID
            WHERE 1=1
        """
        params = []
        if query:
            sql += " AND p.ProductName LIKE %s"
            params.append(f"%{query}%")
        if brand_id:
            sql += " AND p.BrandID = %s"
            params.append(brand_id)
        if category_id:
            sql += " AND p.CategoryID = %s"
            params.append(category_id)

        sql += " ORDER BY p.ProductID ASC"
        products = db.query_all(sql, params)

        for prod in products:
            var_rows = db.query_all(
                "SELECT Size FROM PRODUCT_VARIANT WHERE ProductID = %s ORDER BY CAST(Size AS UNSIGNED), Size",
                (prod['ProductID'],)
            )
            prod['sizes'] = [v['Size'] for v in var_rows]

        brands = db.query_all("SELECT BrandID, BrandName FROM BRAND ORDER BY BrandName")
        categories = db.query_all("SELECT CategoryID, CategoryName FROM CATEGORY ORDER BY CategoryName")

        return render_template(
            'customer/catalog.html',
            products=products,
            brands=brands,
            categories=categories,
            search_query=query,
            selected_brand=brand_id,
            selected_category=category_id
        )

    @app.route('/customer/product/<product_id>')
    def customer_product_detail(product_id):
        product = db.query_one("""
            SELECT p.ProductID, p.ProductName, p.BasePrice, p.DiscountPercent,
                   """ + ACTIVE_DISCOUNT_SQL + """ AS DiscountActive,
                   """ + EFFECTIVE_PRICE_SQL + """ AS EffectivePrice,
                   p.DiscountEnd, b.BrandName, c.CategoryName
            FROM PRODUCT p
            INNER JOIN BRAND b ON p.BrandID = b.BrandID
            INNER JOIN CATEGORY c ON p.CategoryID = c.CategoryID
            WHERE p.ProductID = %s
        """, (product_id,))

        if not product:
            flash('Produk tidak ditemukan.', 'danger')
            return redirect(url_for('customer_catalog'))

        variants = db.query_all("""
            SELECT VariantID, SKU, Size
            FROM PRODUCT_VARIANT
            WHERE ProductID = %s
            ORDER BY CAST(Size AS UNSIGNED), Size
        """, (product_id,))

        store_stocks = db.query_all("""
            SELECT s.StoreID, s.StoreName, s.City, s.Address,
                   COALESCE(SUM(ist.Quantity), 0) AS TotalStock
            FROM STORE s
            LEFT JOIN INVENTORY_STOCK ist ON s.StoreID = ist.StoreID
                AND ist.VariantID IN (SELECT VariantID FROM PRODUCT_VARIANT WHERE ProductID = %s)
            GROUP BY s.StoreID, s.StoreName, s.City, s.Address
            ORDER BY s.StoreID ASC
        """, (product_id,))

        detailed_stocks = db.query_all("""
            SELECT s.StoreName, s.City, pv.SKU, pv.Size, COALESCE(ist.Quantity, 0) AS Quantity
            FROM STORE s
            CROSS JOIN PRODUCT_VARIANT pv
            LEFT JOIN INVENTORY_STOCK ist ON s.StoreID = ist.StoreID AND pv.VariantID = ist.VariantID
            WHERE pv.ProductID = %s
            ORDER BY s.StoreID ASC, CAST(pv.Size AS UNSIGNED), pv.Size ASC
        """, (product_id,))

        return render_template(
            'customer/product_detail.html',
            product=product,
            variants=variants,
            store_stocks=store_stocks,
            detailed_stocks=detailed_stocks
        )

    @app.route('/api/prices')
    def api_prices():
        """Mengembalikan harga efektif dan status diskon terbaru semua produk dalam format JSON."""
        rows = db.query_all("""
            SELECT p.ProductID, p.BasePrice, p.DiscountPercent,
                   """ + ACTIVE_DISCOUNT_SQL + """ AS DiscountActive,
                   """ + EFFECTIVE_PRICE_SQL + """ AS EffectivePrice,
                   p.DiscountEnd
            FROM PRODUCT p
            ORDER BY p.ProductID ASC
        """)
        prices = {}
        for row in rows:
            prices[row['ProductID']] = {
                'ProductID': row['ProductID'],
                'BasePrice': float(row['BasePrice']),
                'DiscountPercent': float(row['DiscountPercent'] or 0),
                'DiscountActive': bool(row['DiscountActive']),
                'EffectivePrice': float(row['EffectivePrice']),
                'DiscountEnd': row['DiscountEnd'].strftime('%d-%m-%Y %H:%M') if row['DiscountEnd'] else None,
            }
        resp = jsonify(prices)
        resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        return resp

    @app.route('/customer/cart')
    def customer_cart():
        cart = session.get('cart', [])
        cart_items = []
        total_amount = Decimal('0.00')
        total_qty = 0

        for item in cart:
            var = db.query_one("""
                SELECT pv.VariantID, pv.SKU, pv.Size, p.ProductID, p.ProductName, p.BasePrice, p.DiscountPercent,
                       """ + ACTIVE_DISCOUNT_SQL + """ AS DiscountActive,
                       """ + EFFECTIVE_PRICE_SQL + """ AS EffectivePrice,
                       b.BrandName, c.CategoryName
                FROM PRODUCT_VARIANT pv
                INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
                INNER JOIN BRAND b ON p.BrandID = b.BrandID
                INNER JOIN CATEGORY c ON p.CategoryID = c.CategoryID
                WHERE pv.VariantID = %s
            """, (item['variant_id'],))
            if var:
                current_price = Decimal(str(var['EffectivePrice']))
                qty = int(item['quantity'])
                subtotal = current_price * qty
                total_amount += subtotal
                total_qty += qty
                cart_items.append({
                    'VariantID': var['VariantID'],
                    'ProductID': var['ProductID'],
                    'SKU': var['SKU'],
                    'Size': var['Size'],
                    'ProductName': var['ProductName'],
                    'BrandName': var['BrandName'],
                    'CategoryName': var['CategoryName'],
                    'ChargedPrice': current_price,
                    'BasePrice': var['BasePrice'],
                    'DiscountActive': bool(var['DiscountActive']),
                    'DiscountPercent': var['DiscountPercent'],
                    'Quantity': qty,
                    'Subtotal': subtotal
                })

        stores = db.query_all("SELECT StoreID, StoreName, City FROM STORE ORDER BY StoreID")
        stock_map = {
            (r['StoreID'], r['VariantID']): r['Quantity']
            for r in db.query_all("SELECT StoreID, VariantID, Quantity FROM INVENTORY_STOCK")
        }
        for st in stores:
            short = [i['SKU'] for i in cart_items if stock_map.get((st['StoreID'], i['VariantID']), 0) < i['Quantity']]
            st['can_fulfill'] = not short
            st['shortage'] = ', '.join(short)
        any_store_ok = any(st['can_fulfill'] for st in stores)

        return render_template(
            'customer/cart.html',
            cart_items=cart_items,
            total_amount=total_amount,
            total_qty=total_qty,
            stores=stores,
            any_store_ok=any_store_ok
        )

    @app.route('/customer/cart/add', methods=['POST'])
    def customer_add_to_cart():
        variant_id = request.form.get('variant_id', '').strip()
        product_id = request.form.get('product_id', '').strip()
        raw_qty = request.form.get('quantity', '1').strip()

        try:
            qty = int(raw_qty)
        except (TypeError, ValueError):
            flash('Kuantitas harus berupa angka bulat yang valid.', 'warning')
            if product_id:
                return redirect(url_for('customer_product_detail', product_id=product_id))
            return redirect(url_for('customer_catalog'))

        if not variant_id or qty <= 0 or qty > 99:
            flash('Pilihan varian tidak valid atau kuantitas harus antara 1 sampai 99 unit.', 'warning')
            if product_id:
                return redirect(url_for('customer_product_detail', product_id=product_id))
            return redirect(url_for('customer_catalog'))

        var = db.query_one("""
            SELECT pv.VariantID, p.BasePrice
            FROM PRODUCT_VARIANT pv
            INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
            WHERE pv.VariantID = %s
        """, (variant_id,))

        if not var:
            flash('Varian produk tidak ditemukan.', 'danger')
            return redirect(url_for('customer_catalog'))

        if 'cart' not in session:
            session['cart'] = []

        cart = session['cart']
        found = False
        for item in cart:
            if item['variant_id'] == variant_id:
                if item['quantity'] + qty > 99:
                    flash('Total kuantitas satu varian di keranjang maksimal 99 unit.', 'warning')
                    return redirect(url_for('customer_cart'))
                item['quantity'] += qty
                found = True
                break

        if not found:
            cart.append({
                'variant_id': variant_id,
                'quantity': qty
            })

        session['cart'] = cart
        session.modified = True
        flash('Produk berhasil ditambahkan ke keranjang belanja!', 'success')
        return redirect(url_for('customer_cart'))

    @app.route('/customer/cart/remove/<variant_id>', methods=['POST'])
    def customer_remove_from_cart(variant_id):
        cart = session.get('cart', [])
        session['cart'] = [item for item in cart if item['variant_id'] != variant_id]
        session.modified = True
        flash('Item berhasil dibatalkan dan dihapus dari keranjang.', 'info')
        return redirect(url_for('customer_cart'))

    @app.route('/customer/cart/clear', methods=['POST'])
    def customer_clear_cart():
        session['cart'] = []
        session.modified = True
        flash('Keranjang belanja berhasil dikosongkan.', 'info')
        return redirect(url_for('customer_cart'))

    @app.route('/customer/checkout', methods=['POST'])
    def customer_checkout():
        if session.get('role') != 'customer':
            flash('Silakan masuk terlebih dahulu untuk menyelesaikan pesanan Anda.', 'warning')
            return redirect(url_for('auth_page'))

        customer_id = session.get('user_id')
        store_id = request.form.get('store_id', '').strip()
        channel = request.form.get('channel', 'Online-Web').strip()
        cart = session.get('cart', [])

        if not cart:
            flash('Keranjang belanja Anda kosong.', 'warning')
            return redirect(url_for('customer_cart'))

        if not store_id:
            flash('Silakan pilih gerai pemenuhan (Ship-from-Store).', 'warning')
            return redirect(url_for('customer_cart'))

        if channel not in ('Online-Web', 'Online-App'):
            flash('Kanal transaksi tidak valid.', 'warning')
            return redirect(url_for('customer_cart'))

        try:
            with db.transaction() as cur:
                cur.execute("SELECT StoreID, StoreName FROM STORE WHERE StoreID = %s", (store_id,))
                store_row = cur.fetchone()
                if not store_row:
                    raise ValueError('Gerai pemenuhan tidak ditemukan.')
                st_name = store_row['StoreName']

                ordered_cart = sorted(cart, key=lambda x: x['variant_id'])
                checkout_items = []

                for item in ordered_cart:
                    qty = int(item['quantity'])
                    if qty <= 0:
                        raise ValueError('Kuantitas item di keranjang tidak valid.')

                    cur.execute("""
                        SELECT pv.VariantID, pv.SKU, p.ProductName, p.BasePrice,
                               """ + EFFECTIVE_PRICE_SQL + """ AS EffectivePrice
                        FROM PRODUCT_VARIANT pv
                        INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
                        WHERE pv.VariantID = %s
                        FOR SHARE OF p
                    """, (item['variant_id'],))
                    var_row = cur.fetchone()
                    if not var_row:
                        raise ValueError('Salah satu varian produk di keranjang sudah tidak tersedia.')

                    raw_seen = request.form.get(f"price_{item['variant_id']}", '').strip()
                    try:
                        seen_price = Decimal(raw_seen)
                    except (InvalidOperation, ValueError):
                        raise ValueError('Konfirmasi harga tidak ditemukan. Silakan muat ulang halaman keranjang lalu coba lagi.')
                    current_price = Decimal(str(var_row['EffectivePrice']))
                    if seen_price != current_price:
                        raise ValueError(
                            f"Harga '{var_row['ProductName']}' berubah dari {rupiah(seen_price)} (di keranjang) "
                            f"menjadi {rupiah(current_price)}. Pesanan BELUM dibuat; periksa harga terbaru di keranjang "
                            f"lalu konfirmasi ulang."
                        )

                    cur.execute(
                        "SELECT Quantity FROM INVENTORY_STOCK WHERE StoreID = %s AND VariantID = %s FOR UPDATE",
                        (store_id, item['variant_id'])
                    )
                    stock_row = cur.fetchone()
                    current_qty = stock_row['Quantity'] if stock_row else 0
                    if current_qty < qty:
                        raise ValueError(
                            f"Stok fisik untuk SKU '{var_row['SKU']}' di gerai '{st_name}' tidak mencukupi "
                            f"(Tersisa: {current_qty}, Diminta: {qty}). Silakan pilih gerai pemenuhan lain atau kurangi kuantitas."
                        )

                    checkout_items.append({
                        'variant_id': var_row['VariantID'],
                        'quantity': qty,
                        'charged_price': current_price
                    })

                cur.execute("""
                    INSERT INTO ORDERS (OrderDate, Channel, OrderStatus, CancelReason, TotalAmount, CustomerID, StoreID)
                    VALUES (NOW(), %s, 'Processing', NULL, 0.00, %s, %s)
                """, (channel, customer_id, store_id))
                order_id = cur.lastrowid

                for idx, item in enumerate(checkout_items, start=1):
                    cur.execute("""
                        INSERT INTO ORDER_DETAIL (OrderID, LineNo, VariantID, Quantity, ChargedPrice)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (order_id, idx, item['variant_id'], item['quantity'], item['charged_price']))

                    cur.execute("""
                        UPDATE INVENTORY_STOCK
                        SET Quantity = Quantity - %s
                        WHERE StoreID = %s AND VariantID = %s
                    """, (item['quantity'], store_id, item['variant_id']))

            session['cart'] = []
            session.modified = True
            flash(f'Pesanan #{order_id} berhasil diterbitkan dan dialokasikan ke gerai pemenuhan!', 'success')
            return redirect(url_for('customer_orders'))

        except ValueError as ve:
            flash(str(ve), 'danger')
            return redirect(url_for('customer_cart'))
        except Exception:
            app.logger.exception('Gagal memproses transaksi checkout')
            flash('Gagal memproses pesanan karena kendala sistem atau data transaksi tidak valid. Silakan coba lagi.', 'danger')
            return redirect(url_for('customer_cart'))

    @app.route('/customer/profile', methods=['GET', 'POST'])
    @login_required(role='customer')
    def customer_profile():
        """R6: satu CustomerID = satu profil akun; alamat pengiriman bebas (rumah/kantor), tidak harus unik."""
        cid = session.get('user_id')
        if request.method == 'POST':
            name = request.form.get('customer_name', '').strip()
            phone = request.form.get('phone', '').strip()
            address = request.form.get('address', '').strip()
            if not name or not phone or not address:
                flash('Nama, nomor telepon, dan alamat pengiriman wajib diisi.', 'warning')
            elif len(name) > 100 or len(address) > 255:
                flash('Nama maksimal 100 karakter dan alamat maksimal 255 karakter.', 'warning')
            elif not re.fullmatch(r'\+?[0-9][0-9 \-]{7,18}[0-9]', phone):
                flash('Nomor telepon harus berupa angka (8 sampai 20 digit, boleh diawali +).', 'warning')
            else:
                try:
                    db.execute(
                        "UPDATE CUSTOMER SET CustomerName = %s, Phone = %s, Address = %s WHERE CustomerID = %s",
                        (name, phone, address, cid)
                    )
                    session['user_name'] = name
                    flash('Profil berhasil diperbarui. Alamat baru dipakai untuk pengiriman pesanan berikutnya.', 'success')
                except Exception:
                    app.logger.exception('Gagal memperbarui profil')
                    flash('Gagal memperbarui profil karena kendala sistem.', 'danger')
            return redirect(url_for('customer_profile'))
        customer = db.query_one(
            "SELECT CustomerID, CustomerName, Email, Phone, Address FROM CUSTOMER WHERE CustomerID = %s",
            (cid,)
        )
        return render_template('customer/profile.html', customer=customer)

    @app.route('/customer/orders')
    @login_required(role='customer')
    def customer_orders():
        customer_id = session.get('user_id')
        orders = db.query_all("""
            SELECT o.OrderID, o.OrderDate, o.Channel, o.OrderStatus, o.CancelReason, o.TotalAmount,
                   s.StoreName, s.City
            FROM ORDERS o
            INNER JOIN STORE s ON o.StoreID = s.StoreID
            WHERE o.CustomerID = %s
            ORDER BY o.OrderID DESC
        """, (customer_id,))

        for o in orders:
            items = db.query_all("""
                SELECT od.LineNo, od.Quantity, od.ChargedPrice,
                       pv.SKU, pv.Size, p.ProductName, b.BrandName, c.CategoryName
                FROM ORDER_DETAIL od
                INNER JOIN PRODUCT_VARIANT pv ON od.VariantID = pv.VariantID
                INNER JOIN PRODUCT p ON pv.ProductID = p.ProductID
                INNER JOIN BRAND b ON p.BrandID = b.BrandID
                INNER JOIN CATEGORY c ON p.CategoryID = c.CategoryID
                WHERE od.OrderID = %s
                ORDER BY od.LineNo ASC
            """, (o['OrderID'],))
            o['order_items'] = items

        return render_template('customer/orders.html', orders=orders)

    @app.route('/customer/orders/<int:order_id>/cancel', methods=['POST'])
    @login_required(role='customer')
    def customer_cancel_order(order_id):
        customer_id = session.get('user_id')
        reason = request.form.get('cancel_reason', '').strip()
        if reason == 'lainnya':
            reason = request.form.get('custom_reason', '').strip()

        if not reason:
            flash('Alasan pembatalan wajib diisi sesuai aturan integritas transaksi.', 'warning')
            return redirect(url_for('customer_orders'))

        try:
            with db.transaction() as cur:
                cur.execute(
                    "SELECT OrderID, OrderStatus, StoreID FROM ORDERS WHERE OrderID = %s AND CustomerID = %s FOR UPDATE",
                    (order_id, customer_id)
                )
                order = cur.fetchone()
                if not order:
                    raise ValueError('Pesanan tidak ditemukan atau bukan milik Anda.')

                if order['OrderStatus'] != 'Processing':
                    raise ValueError('Hanya pesanan berstatus Processing yang dapat dibatalkan.')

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
                    WHERE OrderID = %s AND OrderStatus = 'Processing'
                """, (reason, order_id))

            flash(f'Pesanan #{order_id} berhasil dibatalkan dan saldo stok gerai telah dikembalikan.', 'info')
        except ValueError as ve:
            flash(str(ve), 'warning')
        except Exception:
            app.logger.exception('Gagal membatalkan pesanan oleh pelanggan')
            flash('Gagal membatalkan pesanan karena kendala sistem. Silakan coba lagi.', 'danger')

        return redirect(url_for('customer_orders'))