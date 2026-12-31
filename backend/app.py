"""Flask application factory and entry point for SubGuard."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import Flask, jsonify, send_from_directory

from backend.db import init_db, resolve_db_path
from backend.routes.api import api_bp

FRONTEND_DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"


def create_app(db_path: Path | str | None = None) -> Flask:
    """Create and configure an isolated SubGuard Flask application."""
    load_dotenv()
    app = Flask(__name__)

    resolved_db = resolve_db_path(db_path)
    app.config["DB_PATH"] = resolved_db
    init_db(resolved_db)

    @app.get("/health")
    def health() -> tuple[Any, int]:
        return jsonify({"status": "ok", "service": "subguard"}), 200

    app.register_blueprint(api_bp)
    app.register_blueprint(api_bp, name="api_prefixed", url_prefix="/api")

    @app.get("/")
    def serve_dashboard_index() -> Any:
        index_path = FRONTEND_DIST_DIR / "index.html"
        if index_path.exists():
            return send_from_directory(FRONTEND_DIST_DIR, "index.html")
        return jsonify({"status": "ok", "service": "subguard", "ui": "not_built"}), 200

    @app.get("/assets/<path:filename>")
    def serve_dashboard_assets(filename: str) -> Any:
        assets_dir = FRONTEND_DIST_DIR / "assets"
        if assets_dir.exists():
            return send_from_directory(assets_dir, filename)
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(404)
    def handle_not_found(_exc: Exception) -> tuple[Any, int]:
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_exc: Exception) -> tuple[Any, int]:
        return jsonify({"error": "Method not allowed."}), 405

    @app.errorhandler(500)
    def handle_internal_error(_exc: Exception) -> tuple[Any, int]:
        return jsonify({"error": "Internal server error."}), 500

    return app


if __name__ == "__main__":
    app = create_app()
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0").lower() in ("1", "true", "yes")
    app.run(host=host, port=port, debug=debug)
