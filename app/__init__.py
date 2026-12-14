from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from . import db
from .routes import bp


def create_app(config=None):
    app = Flask(__name__, static_folder="static", static_url_path="")
    app.config["DATABASE"] = "instance/healthtrack.db"
    if config:
        app.config.update(config)

    db.init_app(app)
    app.register_blueprint(bp)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.errorhandler(HTTPException)
    def http_error(e):
        return jsonify(error=e.description), e.code

    @app.errorhandler(Exception)
    def unexpected(e):
        app.logger.exception("Unhandled error")
        return jsonify(error="Internal server error"), 500

    return app
