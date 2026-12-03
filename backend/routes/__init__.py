from routes.auth import register_auth_routes
from routes.customer import register_customer_routes
from routes.admin import register_admin_routes


def register_all_routes(app):
    """Mendaftarkan seluruh 41 rute aplikasi tanpa mengubah nama endpoint."""
    register_auth_routes(app)
    register_customer_routes(app)
    register_admin_routes(app)