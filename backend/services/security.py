import secrets
from functools import wraps
from flask import request, redirect, url_for, session, flash, abort


def get_csrf_token():
    """Menghasilkan dan menyimpan token CSRF per sesi pengguna."""
    token = session.get('csrf_token')
    if not token:
        token = secrets.token_hex(32)
        session['csrf_token'] = token
    return token


def verify_csrf():
    """Memvalidasi token CSRF pada setiap permintaan POST yang mengubah data."""
    if request.method == 'POST':
        session_token = session.get('csrf_token', '')
        form_token = request.form.get('csrf_token') or request.headers.get('X-CSRFToken', '')
        if not session_token or not form_token or not secrets.compare_digest(str(session_token), str(form_token)):
            abort(403)


def login_required(role=None):
    """Decorator pembatasan akses berbasis peran (RBAC)."""
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if 'user_id' not in session:
                flash('Silakan masuk (login) terlebih dahulu.', 'warning')
                return redirect(url_for('auth_page'))
            if role and session.get('role') != role:
                flash('Akses ditolak. Anda tidak memiliki izin untuk halaman tersebut.', 'danger')
                return redirect(
                    url_for('customer_catalog') if session.get('role') == 'customer' else url_for('admin_dashboard')
                )
            return f(*args, **kwargs)
        return wrapped
    return decorator