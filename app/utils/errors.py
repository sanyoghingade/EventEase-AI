from flask import Flask, jsonify
from app.extensions import jwt
from app.utils.validators import ServiceError


def register_error_handlers(app: Flask) -> None:
    """Register uniform JSON error handlers and JWT error responses."""

    @app.errorhandler(ServiceError)
    def handle_service_error(err: ServiceError):
        payload = {"error": err.message}
        if err.details:
            payload["details"] = err.details
        return jsonify(payload), err.status_code

    @app.errorhandler(404)
    def handle_not_found(_err):
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(413)
    def handle_file_too_large(_err):
        return jsonify({"error": "Uploaded file exceeds maximum allowed size"}), 413

    @app.errorhandler(500)
    def handle_internal_error(_err):
        return jsonify({"error": "An unexpected internal error occurred"}), 500

    @jwt.unauthorized_loader
    def handle_missing_token(_reason):
        return jsonify({"error": "Authentication token is missing"}), 401

    @jwt.invalid_token_loader
    def handle_invalid_token(_reason):
        return jsonify({"error": "Invalid authentication token"}), 401

    @jwt.expired_token_loader
    def handle_expired_token(_jwt_header, _jwt_payload):
        return jsonify({"error": "Authentication token has expired"}), 401
