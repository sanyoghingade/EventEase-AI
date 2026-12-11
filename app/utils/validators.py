import re

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class ServiceError(Exception):
    """Structured application error mapped cleanly to HTTP status codes."""

    def __init__(self, message: str, status_code: int = 400, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def validate_email(email: str | None) -> str:
    cleaned = (email or "").strip().lower()
    if not cleaned or not EMAIL_REGEX.match(cleaned):
        raise ServiceError("Please provide a valid email address.", 400)
    return cleaned


def validate_password(password: str | None, field_name: str = "Password") -> str:
    if not password or len(password) < 6:
        raise ServiceError(f"{field_name} must be at least 6 characters long.", 400)
    if len(password) > 128:
        raise ServiceError(f"{field_name} is too long.", 400)
    return password


def validate_non_empty_string(value: str | None, field_name: str, max_len: int = 180) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ServiceError(f"{field_name} is required.", 400)
    if len(cleaned) > max_len:
        raise ServiceError(f"{field_name} must not exceed {max_len} characters.", 400)
    return cleaned


def normalize_interests(raw_interests) -> str:
    """Normalize either a comma-separated string or list of tags into a clean CSV string."""
    if raw_interests is None:
        return ""
    if isinstance(raw_interests, list):
        items = [str(item).strip() for item in raw_interests if str(item).strip()]
    else:
        items = [part.strip() for part in str(raw_interests).split(",") if part.strip()]
    # Deduplicate while preserving order
    seen = set()
    unique = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return ", ".join(unique)[:500]
