import os
import re
import json
from decimal import Decimal
from flask import url_for

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INBOX_FILE = os.path.join(BACKEND_DIR, 'reset_inbox.json')
PRODUCT_IMAGE_DIR = os.path.abspath(
    os.path.join(BACKEND_DIR, '..', 'frontend', 'static', 'images', 'products')
)
IMAGE_EXTENSIONS = ('.jpeg', '.jpg', '.png', '.webp')


def rupiah(value):
    """Format angka ke 'Rp 1.500.000' untuk pesan notifikasi."""
    return 'Rp ' + f"{Decimal(str(value)):,.0f}".replace(',', '.')


def get_product_image_url(product_name, product_id=None):
    """Mencocokkan gambar produk dari folder static/images/products tanpa mengubah skema DB."""
    if not os.path.isdir(PRODUCT_IMAGE_DIR):
        return None
    candidates = []
    for val in (product_name, product_id):
        if val:
            raw = str(val).strip()
            slug = re.sub(r'[^a-z0-9]+', '-', raw.lower()).strip('-')
            candidates.extend([raw.lower(), slug])
    files_by_stem = {}
    for fname in os.listdir(PRODUCT_IMAGE_DIR):
        stem, ext = os.path.splitext(fname)
        if ext.lower() in IMAGE_EXTENSIONS:
            files_by_stem.setdefault(stem.lower(), fname)
    for key in candidates:
        if key in files_by_stem:
            return url_for('static', filename=f"images/products/{files_by_stem[key]}")
    return None


def load_reset_inbox():
    """Membaca daftar permintaan reset password dari log JSON lokal (tanpa menambah tabel DB)."""
    if not os.path.exists(INBOX_FILE):
        return []
    try:
        with open(INBOX_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return []


def save_reset_inbox(items):
    """Menyimpan daftar permintaan reset password ke log JSON lokal."""
    with open(INBOX_FILE, 'w', encoding='utf-8') as f:
        json.dump(items, f, ensure_ascii=False, indent=2)