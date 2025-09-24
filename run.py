from flask import Flask, render_template
from flask_cors import CORS
from dotenv import load_dotenv
from pathlib import Path
from models import db
from werkzeug.exceptions import RequestEntityTooLarge
import logging
from logging.handlers import RotatingFileHandler

load_dotenv()

VERSION = "v0.1.0"  # tag que publiqué en GitHub

def create_app():
    app = Flask(__name__)

    # logs/app.log con rotación (1 MB, 5 archivos)
    log_dir = Path("logs"); log_dir.mkdir(exist_ok=True)
    handler = RotatingFileHandler(log_dir / "app.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter('[%(asctime)s] %(levelname)s %(name)s: %(message)s'))
    handler.setLevel(logging.INFO)
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)

    # Máx 20 MB por subida
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024         # si se pasa, devuelve 413
    app.config["JSON_AS_ASCII"] = False

    CORS(app, resources={r"/api/*": {"origins": "*"}})  # permitir llamadas cross-origin a /api/*
    # Garantiza workdir existente
    Path("workdir").mkdir(exist_ok=True)

    # Registrar blueprint /api
    from blueprints.caption import bp as caption_bp
    app.register_blueprint(caption_bp, url_prefix="/api")

    # --- Base de datos (SQLite local por ahora) ---
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///app.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)

    with app.app_context():
        from models.user import User  # registra el modelo
        db.create_all()

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/health")
    def health():
        return {"ok": True, "version": VERSION}
    
    @app.errorhandler(RequestEntityTooLarge)
    def too_large(e):
        return {"error": "Archivo demasiado grande", "limit_mb": 20}, 413
   
    return app


app = create_app()

if __name__ == "__main__":
    # Local dev
    app.run(host="0.0.0.0", port=8080, debug=True)
