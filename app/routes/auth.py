from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, set_access_cookies, unset_jwt_cookies
from app.services.auth_service import authenticate_user, register_user, update_user_profile
from app.utils.decorators import get_current_user, role_required

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    payload = request.get_json(silent=True) or {}
    user, token = register_user(payload)
    response = jsonify(
        {
            "message": "Registration successful",
            "access_token": token,
            "user": user.to_dict(),
        }
    )
    set_access_cookies(response, token)
    return response, 201


@auth_bp.post("/login")
def login():
    payload = request.get_json(silent=True) or {}
    user, token = authenticate_user(payload)
    response = jsonify(
        {
            "message": "Login successful",
            "access_token": token,
            "user": user.to_dict(),
        }
    )
    set_access_cookies(response, token)
    return response, 200


@auth_bp.post("/logout")
def logout():
    response = jsonify({"message": "Logged out successfully"})
    unset_jwt_cookies(response)
    return response, 200


@auth_bp.get("/me")
@jwt_required()
def me():
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required or account deactivated"}), 401
    return jsonify({"user": user.to_dict()}), 200


@auth_bp.put("/profile")
@jwt_required()
def update_profile():
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required or account deactivated"}), 401
    payload = request.get_json(silent=True) or {}
    updated = update_user_profile(user, payload)
    return jsonify({"message": "Profile updated successfully", "user": updated.to_dict()}), 200


@auth_bp.get("/admin-check")
@role_required("admin")
def admin_check():
    """Verify admin RBAC enforcement."""
    user = get_current_user()
    return jsonify({"message": "Admin access verified", "admin_email": user.email}), 200
