import os
from pathlib import Path
from dotenv import load_dotenv

# Muat variabel lingkungan dari file .env di direktori backend
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / '.env')


def _require_env(key):
    val = os.environ.get(key)
    if not val:
        raise RuntimeError(
            f"Konfigurasi wajib '{key}' tidak ditemukan di file .env atau environment variables."
        )
    return val


class Config:
    FLASK_DEBUG = os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
    HOST = os.environ.get('HOST', '127.0.0.1').strip() or '127.0.0.1'
    SECRET_KEY = _require_env('SECRET_KEY')

    DB_HOST = os.environ.get('DB_HOST', '127.0.0.1')
    DB_PORT = int(os.environ.get('DB_PORT', 3306))
    DB_USER = os.environ.get('DB_USER', 'root')
    DB_PASSWORD = os.environ.get('DB_PASS') if os.environ.get('DB_PASS') is not None else os.environ.get('DB_PASSWORD', '')
    DB_NAME = os.environ.get('DB_NAME', 'sports_station_db')

    # Akun Owner / Admin Toko (diambil wajib dari .env, tanpa fallback di kode)
    OWNER_EMAIL = _require_env('OWNER_EMAIL')
    OWNER_NAME = os.environ.get('OWNER_NAME', 'Owner Sports Station')
    OWNER_PASSWORD_HASH = _require_env('OWNER_PASSWORD_HASH')