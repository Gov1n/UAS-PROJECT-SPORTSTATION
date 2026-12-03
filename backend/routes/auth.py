import re
import uuid
from datetime import datetime
from flask import render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import pymysql

from config import Config
import db
from services.helpers import load_reset_inbox, save_reset_inbox


def register_auth_routes(app):
    @app.route('/')
    def home():
        if session.get('role') == 'admin':
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('customer_catalog'))

    @app.route('/login')
    def auth_page():
        return render_template('auth.html')

    @app.route('/login/customer', methods=['POST'])
    def login_customer():
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        cust = db.query_one(
            'SELECT CustomerID, CustomerName, Email, PasswordHash FROM CUSTOMER WHERE Email = %s',
            (email,)
        )
        if not cust or not check_password_hash(cust['PasswordHash'], password):
            flash('Email atau kata sandi pelanggan tidak valid.', 'danger')
            return redirect(url_for('auth_page'))

        session['user_id'] = cust['CustomerID']
        session['user_name'] = cust['CustomerName']
        session['email'] = cust['Email']
        session['role'] = 'customer'
        if 'cart' not in session:
            session['cart'] = []

        flash(f"Selamat datang kembali, {cust['CustomerName']}!", 'success')
        return redirect(url_for('customer_catalog'))

    @app.route('/register', methods=['POST'])
    def register_customer():
        name = request.form.get('customer_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        password = request.form.get('password', '').strip()

        if not name or not email or not phone or not address or not password:
            flash('Semua kolom formulir pendaftaran wajib diisi.', 'warning')
            return redirect(url_for('auth_page'))

        if len(password) < 6:
            flash('Kata sandi minimal harus terdiri dari 6 karakter.', 'warning')
            return redirect(url_for('auth_page'))

        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email) or len(email) > 100:
            flash('Format alamat email tidak valid.', 'warning')
            return redirect(url_for('auth_page'))
        if not re.fullmatch(r'\+?[0-9][0-9 \-]{7,18}[0-9]', phone):
            flash('Nomor telepon harus berupa angka (8 sampai 20 digit, boleh diawali +).', 'warning')
            return redirect(url_for('auth_page'))
        if len(name) > 100:
            flash('Nama lengkap maksimal 100 karakter.', 'warning')
            return redirect(url_for('auth_page'))

        existing = db.query_one('SELECT CustomerID FROM CUSTOMER WHERE LOWER(Email) = LOWER(%s)', (email,))
        if existing:
            flash('Alamat email sudah terdaftar. Silakan gunakan email lain atau login.', 'danger')
            return redirect(url_for('auth_page'))

        pwd_hash = generate_password_hash(password)
        try:
            with db.transaction() as cur:
                cur.execute(
                    "SELECT CustomerID FROM CUSTOMER WHERE CustomerID LIKE %s "
                    "ORDER BY CAST(SUBSTRING(CustomerID, 2) AS UNSIGNED) DESC LIMIT 1 FOR UPDATE",
                    ('C%',)
                )
                last_cust = cur.fetchone()
                if last_cust and last_cust['CustomerID'][1:].isdigit():
                    next_num = int(last_cust['CustomerID'][1:]) + 1
                    new_id = f"C{next_num:02d}"
                else:
                    new_id = "C06"

                cur.execute(
                    'INSERT INTO CUSTOMER (CustomerID, CustomerName, Email, Phone, Address, PasswordHash) '
                    'VALUES (%s, %s, %s, %s, %s, %s)',
                    (new_id, name, email, phone, address, pwd_hash)
                )

            session['user_id'] = new_id
            session['user_name'] = name
            session['email'] = email
            session['role'] = 'customer'
            session['cart'] = []
            flash(f'Akun berhasil dibuat dengan ID {new_id}! Selamat berbelanja di Sports Station.', 'success')
            return redirect(url_for('customer_catalog'))
        except pymysql.IntegrityError:
            flash('Email atau ID pelanggan sudah terdaftar. Silakan coba lagi.', 'danger')
            return redirect(url_for('auth_page'))
        except Exception:
            app.logger.exception('Gagal mendaftarkan akun pelanggan baru')
            flash('Terjadi kendala saat mendaftarkan akun. Silakan coba beberapa saat lagi.', 'danger')
            return redirect(url_for('auth_page'))

    @app.route('/login/admin', methods=['POST'])
    def login_admin():
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        if email != Config.OWNER_EMAIL or not check_password_hash(Config.OWNER_PASSWORD_HASH, password):
            flash('Kredensial staf/owner tidak valid.', 'danger')
            return redirect(url_for('auth_page'))

        session['user_id'] = 'OWNER'
        session['user_name'] = Config.OWNER_NAME
        session['email'] = Config.OWNER_EMAIL
        session['role'] = 'admin'

        flash(f"Login Owner berhasil. Selamat bekerja, {Config.OWNER_NAME}!", 'success')
        return redirect(url_for('admin_dashboard'))

    @app.route('/logout')
    def logout():
        session.clear()
        flash('Anda telah keluar dari sistem.', 'info')
        return redirect(url_for('auth_page'))

    @app.route('/forgot-password', methods=['POST'])
    def forgot_password():
        name = request.form.get('customer_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()

        if not name or not email or not phone:
            flash('Harap isi Nama Lengkap, Email, dan Nomor Telepon untuk mengajukan reset kata sandi.', 'warning')
            return redirect(url_for('auth_page'))

        cust = db.query_one(
            """
            SELECT CustomerID, CustomerName, Email, Phone
            FROM CUSTOMER
            WHERE LOWER(Email) = LOWER(%s)
              AND LOWER(CustomerName) = LOWER(%s)
              AND Phone = %s
            """,
            (email, name, phone)
        )

        inbox = load_reset_inbox()
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        inbox.insert(0, {
            'id': uuid.uuid4().hex[:8],
            'timestamp': now_str,
            'customer_id': cust['CustomerID'] if cust else None,
            'customer_name': name,
            'email': email,
            'phone': phone,
            'data_match': bool(cust),
            'status': 'Menunggu Persetujuan Owner',
            'reply': (
                'Data cocok dengan tabel CUSTOMER. Menunggu persetujuan Owner untuk menerbitkan sandi sementara acak.'
                if cust else
                'Kombinasi Nama/Email/Telepon tidak cocok persis dengan tabel CUSTOMER. Perlu tinjauan manual Owner.'
            )
        })
        save_reset_inbox(inbox[:50])

        flash(
            'Permintaan reset kata sandi telah dikirim ke Inbox Owner untuk diverifikasi dan disetujui. '
            'Hubungi Owner/admin gerai untuk mendapatkan kata sandi sementara Anda.',
            'info'
        )
        return redirect(url_for('auth_page'))