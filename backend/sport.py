# Entry point wrapper for Sports Station Omnichannel Web App
from app import app
from config import Config
import os

if __name__ == '__main__':
    host = os.environ.get('HOST', Config.HOST).strip() or '127.0.0.1'
    port = int(os.environ.get('PORT', 5000))
    print("============================================================")
    print("  SPORTS STATION OMNICHANNEL WEB APPLICATION")
    print("  Proyek Basis Data Terintegrasi (UNDIKSHA 2026)")
    print(f"  Running on: http://{host}:{port}")
    if host == '0.0.0.0':
        print(f"  Local URL : http://127.0.0.1:{port}")
    print("============================================================")
    app.run(host=host, port=port, debug=Config.FLASK_DEBUG)
