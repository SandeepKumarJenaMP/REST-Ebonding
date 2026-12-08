import truststore
truststore.inject_into_ssl()

from flask import Flask, jsonify

from src.config import config
from src.routes.incident_routes import incident_bp
from src.utils.logger import logger

from src.sync_worker import (
    start_sync_worker,
    stop_sync_worker
)


def create_app():
    app = Flask(__name__)

    app.config["MAX_CONTENT_LENGTH"] = 100 * 1024

    app.register_blueprint(incident_bp)

    @app.route("/", methods=["GET"])
    def home():
        return jsonify({
            "message": "SDP - ServiceNow Integration API",
            "status": "running"
        })

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "healthy"
        })

    return app


app = create_app()


if __name__ == "__main__":
    logger.info(
        "Integration server running on port %s",
        config.PORT
    )

    start_sync_worker()

    try:
        app.run(
            host=config.HOST,
            port=config.PORT,
            debug=False,
            use_reloader=False
        )

    finally:
        stop_sync_worker()