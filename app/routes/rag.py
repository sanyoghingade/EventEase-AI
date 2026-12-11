from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from app.ai.rag_engine import answer_rag_question, delete_rag_document, ingest_document
from app.models import UploadedDocument
from app.utils.decorators import get_current_user

rag_bp = Blueprint("rag", __name__, url_prefix="/api/rag")


@rag_bp.post("/upload")
@jwt_required()
def upload_document():
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({"error": "Authentication required"}), 401

    file_storage = request.files.get("file")
    raw_event_id = request.form.get("event_id")
    event_id = int(raw_event_id) if raw_event_id and raw_event_id.isdigit() else None

    doc = ingest_document(file_storage, uploader=user, event_id=event_id)
    return jsonify({"message": "Document uploaded and indexed in FAISS", "document": doc.to_dict()}), 201


@rag_bp.get("/documents")
@jwt_required()
def list_documents():
    docs = UploadedDocument.query.order_by(UploadedDocument.created_at.desc()).all()
    return jsonify({"documents": [d.to_dict() for d in docs], "total": len(docs)}), 200


@rag_bp.delete("/documents/<int:doc_id>")
@jwt_required()
def remove_document(doc_id: int):
    user = get_current_user()
    delete_rag_document(doc_id, user)
    return jsonify({"message": "Document removed and FAISS index updated"}), 200


@rag_bp.post("/chat")
@jwt_required()
def rag_chat():
    user = get_current_user()
    payload = request.get_json(silent=True) or {}
    question = payload.get("question") or payload.get("message") or ""
    result = answer_rag_question(question, user=user)
    return jsonify(result), 200
