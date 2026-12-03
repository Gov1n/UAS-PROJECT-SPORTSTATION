import os
from flask import Flask, session

from config import Config
from services.helpers import get_product_image_url
from services.security import get_csrf_token, verify_csrf
from routes import register_all_routes

# Diekspor kembali agar kompatibel penuh dengan skrip pengujian otomatis verify_system.py
from queries.constraint_tests import TEST_DEFINITIONS, execute_constraint_test  # noqa: F401

app = Flask(__name__, template_folder='../frontend/templates', static_folder='../frontend/static')
app.secret_key = Config.SECRET_KEY

# Proteksi CSRF otomatis pada setiap permintaan POST
app.before_request(verify_csrf)


@app.context_processor
def inject_globals():
    """Menyuntikkan jumlah keranjang, fungsi token CSRF, dan pencari gambar produk ke semua template Jinja2."""
    cart = session.get('cart', [])
    total_items = sum(item.get('quantity', 1) for item in cart)
    return {
        'cart_count': total_items,
        'csrf_token': get_csrf_token,
        'product_image': get_product_image_url,
    }


# Daftarkan seluruh 41 rute aplikasi (Auth, Customer, Admin)
register_all_routes(app)

if __name__ == '__main__':
    host = os.environ.get('HOST', Config.HOST).strip() or '127.0.0.1'
    port = int(os.environ.get('PORT', 5000))
    print(f"Starting SPORTS STATION Web App on http://{host}:{port}")
    app.run(host=host, port=port, debug=Config.FLASK_DEBUG)