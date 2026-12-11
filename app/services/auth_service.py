from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models import User
from app.utils.validators import (
    ServiceError,
    normalize_interests,
    validate_email,
    validate_non_empty_string,
    validate_password,
)


def register_user(data: dict) -> tuple[User, str]:
    """Create a new standard user account and issue a JWT access token."""
    full_name = validate_non_empty_string(data.get("full_name"), "Full name", max_len=120)
    email = validate_email(data.get("email"))
    password = validate_password(data.get("password"))
    department = str(data.get("department") or "").strip()[:120]
    interests = normalize_interests(data.get("interests"))

    if User.query.filter_by(email=email).first():
        raise ServiceError("An account with this email already exists.", 409)

    user = User(
        full_name=full_name,
        email=email,
        role="user",  # Never allow self-assignment of admin role via public signup
        department=department,
        interests=interests,
    )
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "email": user.email},
    )
    return user, token


def authenticate_user(data: dict) -> tuple[User, str]:
    """Validate email and password and return user with JWT access token."""
    email = validate_email(data.get("email"))
    password = data.get("password") or ""
    if not password:
        raise ServiceError("Password is required.", 400)

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        raise ServiceError("Invalid email or password.", 401)
    if not user.is_active:
        raise ServiceError("Your account has been deactivated. Contact an administrator.", 403)

    token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "email": user.email},
    )
    return user, token


def update_user_profile(user: User, data: dict) -> User:
    """Update editable profile fields for the authenticated user."""
    if "full_name" in data:
        user.full_name = validate_non_empty_string(data.get("full_name"), "Full name", max_len=120)
    if "department" in data:
        user.department = str(data.get("department") or "").strip()[:120]
    if "interests" in data:
        user.interests = normalize_interests(data.get("interests"))

    if data.get("new_password"):
        current_password = data.get("current_password") or ""
        if not user.check_password(current_password):
            raise ServiceError("Current password is incorrect.", 400)
        new_pw = validate_password(data.get("new_password"), "New password")
        user.set_password(new_pw)

    db.session.commit()
    return user
