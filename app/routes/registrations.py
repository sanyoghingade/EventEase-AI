from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from app.services.registration_service import (
    cancel_registration,
    get_user_registrations,
    register_for_event,
)
from app.utils.decorators import get_current_user

registrations_bp = Blueprint("registrations", __name__, url_prefix="/api")


@registrations_bp.post("/events/<int:event_id>/register")
@jwt_required()
def register_event(event_id: int):
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required or account deactivated"}), 401
    payload = request.get_json(silent=True) or {}
    reg_data = register_for_event(user, event_id, notes=payload.get("notes", ""))
    return jsonify({"message": "Registration confirmed", "registration": reg_data}), 201


@registrations_bp.delete("/registrations/<int:registration_id>")
@jwt_required()
def delete_registration(registration_id: int):
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required or account deactivated"}), 401
    reg = cancel_registration(registration_id, user)
    return jsonify(
        {
            "message": "Registration cancelled successfully",
            "registration": reg.to_dict(include_event=False),
        }
    ), 200


@registrations_bp.get("/my-registrations")
@jwt_required()
def my_registrations():
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required or account deactivated"}), 401
    items = get_user_registrations(user.id)
    return jsonify({"registrations": items, "total": len(items)}), 200
