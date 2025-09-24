from flask import Flask, render_template
from flask_cors import CORS
from dotenv import load_dotenv
from pathlib import Path
from models import db
from werkzeug.exceptions import RequestEntityTooLarge

load_dotenv()

def create_app():
    app = Flask(__name__)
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
        return {"ok": True}
    
    @app.errorhandler(RequestEntityTooLarge)
    def too_large(e):
        return {"error": "Archivo demasiado grande", "limit_mb": 20}, 413
   
    return app


app = create_app()

if __name__ == "__main__":
    # Local dev
    app.run(host="0.0.0.0", port=8080, debug=True)
