from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from app.ai.assistant import (
    answer_assistant_question,
    generate_event_description,
    recommend_events_for_user,
    suggest_tags_and_category,
)
from app.ai.llm_client import get_llm_status
from app.utils.decorators import get_current_user

ai_bp = Blueprint("ai", __name__, url_prefix="/api/ai")


@ai_bp.get("/status")
def ai_status():
    return jsonify(get_llm_status()), 200


@ai_bp.post("/generate-description")
@jwt_required()
def ai_generate_description():
    user = get_current_user()
    payload = request.get_json(silent=True) or {}
    result = generate_event_description(payload, user=user)
    return jsonify(result), 200


@ai_bp.post("/suggest-tags")
@jwt_required()
def ai_suggest_tags():
    payload = request.get_json(silent=True) or {}
    result = suggest_tags_and_category(
        title=payload.get("title", ""),
        description=payload.get("description", ""),
    )
    return jsonify(result), 200


@ai_bp.post("/recommend-events")
@jwt_required()
def ai_recommend_events():
    user = get_current_user()
    payload = request.get_json(silent=True) or {}
    result = recommend_events_for_user(payload.get("interests"), user=user)
    return jsonify(result), 200


@ai_bp.post("/chat")
@jwt_required()
def ai_chat():
    user = get_current_user()
    payload = request.get_json(silent=True) or {}
    question = payload.get("question") or payload.get("message") or ""
    result = answer_assistant_question(question, user=user)
    return jsonify(result), 200
