"""
make_owner_hash.py
==================
Jalankan script ini untuk membuat hash password Owner.
Hasilnya ditempel ke file .env pada baris OWNER_PASSWORD_HASH.

Cara pakai:
    python make_owner_hash.py
"""

from werkzeug.security import generate_password_hash

password = input("Masukkan password Owner baru: ")
hashed = generate_password_hash(password)
print()
print("Salin baris berikut ke file .env:")
print(f"OWNER_PASSWORD_HASH={hashed}")
