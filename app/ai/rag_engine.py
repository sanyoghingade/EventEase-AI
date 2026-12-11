import json
import uuid
from pathlib import Path
import numpy as np
from flask import current_app
from pypdf import PdfReader
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename
from app.ai.llm_client import generate_llm_response
from app.extensions import db
from app.models import AIConversation, DocumentChunk, UploadedDocument, User
from app.utils.validators import ServiceError, validate_non_empty_string


def _get_faiss():
    """Import faiss lazily so non-RAG processes (like MCP stdio) stay lightweight."""
    import faiss

    return faiss

VECTOR_DIM = 512
_VECTORIZER = None


def _get_vectorizer():
    global _VECTORIZER
    if _VECTORIZER is None:
        from sklearn.feature_extraction.text import HashingVectorizer

        _VECTORIZER = HashingVectorizer(
            n_features=VECTOR_DIM,
            alternate_sign=False,
            norm="l2",
            ngram_range=(1, 2),
            stop_words="english",
        )
    return _VECTORIZER


def _rag_paths() -> tuple[Path, Path, Path]:
    store_dir = Path(current_app.config["RAG_STORAGE_DIR"])
    store_dir.mkdir(parents=True, exist_ok=True)
    docs_dir = store_dir / "files"
    docs_dir.mkdir(parents=True, exist_ok=True)
    return store_dir / "faiss.index", store_dir / "chunk_ids.json", docs_dir


def _embed_texts(texts: list[str]) -> np.ndarray:
    """Convert text chunks into L2-normalized float32 embeddings for FAISS cosine search."""
    if not texts:
        return np.zeros((0, VECTOR_DIM), dtype=np.float32)
    sparse = _get_vectorizer().transform(texts)
    dense = sparse.toarray().astype(np.float32)
    # Normalize each vector defensively for inner-product cosine similarity
    norms = np.linalg.norm(dense, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (dense / norms).astype(np.float32)


def extract_text_from_file(file_path: Path, ext: str) -> str:
    """Extract plain text from uploaded .pdf, .txt, or .md files."""
    if ext == "pdf":
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    return file_path.read_text(encoding="utf-8", errors="ignore").strip()


def split_text_into_chunks(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
    """Split document text into overlapping chunks for accurate retrieval."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        if end < len(cleaned):
            # Try to break near a space so words aren't cut mid-token
            space_idx = cleaned.rfind(" ", start + step // 2, end)
            if space_idx > start:
                end = space_idx
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(cleaned):
            break
        start = max(start + 1, end - overlap)
    return chunks


def rebuild_faiss_index() -> int:
    """Rebuild the FAISS IndexFlatIP from all DocumentChunk rows in the database."""
    faiss = _get_faiss()
    index_path, map_path, _ = _rag_paths()
    all_chunks = DocumentChunk.query.order_by(DocumentChunk.id.asc()).all()

    index = faiss.IndexFlatIP(VECTOR_DIM)
    chunk_ids: list[int] = []

    if all_chunks:
        vectors = _embed_texts([c.content for c in all_chunks])
        index.add(vectors)
        for idx, chunk in enumerate(all_chunks):
            chunk.vector_id = idx
            chunk_ids.append(chunk.id)
        db.session.commit()

    faiss.write_index(index, str(index_path))
    map_path.write_text(json.dumps(chunk_ids), encoding="utf-8")
    return len(chunk_ids)


def _load_or_rebuild_index():
    faiss = _get_faiss()
    index_path, map_path, _ = _rag_paths()
    if index_path.exists() and map_path.exists():
        index = faiss.read_index(str(index_path))
        chunk_ids = json.loads(map_path.read_text(encoding="utf-8"))
        if index.ntotal == len(chunk_ids):
            return index, chunk_ids
    rebuild_faiss_index()
    index = faiss.read_index(str(index_path))
    chunk_ids = json.loads(map_path.read_text(encoding="utf-8"))
    return index, chunk_ids


def ingest_document(file_storage: FileStorage | None, uploader: User, event_id: int | None = None) -> UploadedDocument:
    """Validate, store, extract, chunk, and index an uploaded PDF/TXT/MD document."""
    if not file_storage or not file_storage.filename:
        raise ServiceError("Please select a file to upload.", 400)

    original_name = secure_filename(file_storage.filename)
    if "." not in original_name:
        raise ServiceError("Uploaded file must have a valid extension (.pdf, .txt, .md).", 400)

    ext = original_name.rsplit(".", 1)[1].lower()
    allowed = current_app.config.get("ALLOWED_DOC_EXTENSIONS", {"pdf", "txt", "md"})
    if ext not in allowed:
        raise ServiceError(f"Unsupported file type '.{ext}'. Allowed: {', '.join(sorted(allowed))}.", 400)

    _, _, docs_dir = _rag_paths()
    stored_name = f"doc_{uuid.uuid4().hex[:12]}.{ext}"
    saved_path = docs_dir / stored_name
    file_storage.save(saved_path)

    file_size = saved_path.stat().st_size
    if file_size == 0:
        saved_path.unlink(missing_ok=True)
        raise ServiceError("Uploaded file is empty.", 400)

    try:
        extracted_text = extract_text_from_file(saved_path, ext)
    except Exception as exc:
        saved_path.unlink(missing_ok=True)
        raise ServiceError(f"Could not extract text from {original_name}: {exc}", 400) from exc

    chunks = split_text_into_chunks(extracted_text)
    if not chunks:
        saved_path.unlink(missing_ok=True)
        raise ServiceError("No readable text content was found in the uploaded document.", 400)

    doc = UploadedDocument(
        filename=stored_name,
        original_name=original_name,
        file_type=ext,
        file_size_bytes=file_size,
        event_id=event_id,
        uploaded_by=uploader.id,
        chunk_count=len(chunks),
        status="indexed",
    )
    db.session.add(doc)
    db.session.flush()

    for idx, chunk_text in enumerate(chunks):
        db.session.add(
            DocumentChunk(
                document_id=doc.id,
                chunk_index=idx,
                content=chunk_text,
            )
        )
    db.session.commit()

    rebuild_faiss_index()
    return doc


def delete_rag_document(doc_id: int, current_user: User) -> None:
    doc = db.session.get(UploadedDocument, doc_id)
    if not doc:
        raise ServiceError("Document not found.", 404)
    if current_user.role != "admin" and doc.uploaded_by != current_user.id:
        raise ServiceError("Forbidden: only an admin or the uploader can delete this document.", 403)

    _, _, docs_dir = _rag_paths()
    (docs_dir / doc.filename).unlink(missing_ok=True)
    db.session.delete(doc)
    db.session.commit()
    rebuild_faiss_index()


def retrieve_relevant_chunks(query: str, top_k: int = 4) -> list[dict]:
    """Search FAISS vector index for the most relevant document chunks."""
    index, chunk_ids = _load_or_rebuild_index()
    if index.ntotal == 0 or not chunk_ids:
        return []

    query_vec = _embed_texts([query])
    k = min(top_k, index.ntotal)
    scores, indices = index.search(query_vec, k)

    results = []
    for score, vec_idx in zip(scores[0], indices[0]):
        if vec_idx < 0 or vec_idx >= len(chunk_ids):
            continue
        chunk = db.session.get(DocumentChunk, chunk_ids[vec_idx])
        if not chunk:
            continue
        results.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "document_name": chunk.document.original_name if chunk.document else "Unknown",
                "chunk_index": chunk.chunk_index,
                "score": round(float(score), 4),
                "excerpt": chunk.content,
            }
        )
    return results


def answer_rag_question(question: str, user: User | None = None, top_k: int = 4) -> dict:
    """Retrieve matching chunks via FAISS and generate a grounded answer with citations."""
    clean_q = validate_non_empty_string(question, "Question", max_len=1500)
    sources = retrieve_relevant_chunks(clean_q, top_k=top_k)

    if not sources or all(s["score"] <= 0.0 for s in sources):
        answer = (
            "No matching information was found in the currently indexed event documents. "
            "Please upload a relevant PDF or text document first, or rephrase your question."
        )
        return {
            "answer": answer,
            "sources": [],
            "provider_used": "rag-retrieval",
            "is_demo_mode": True,
            "notice": "No relevant document chunks matched your query.",
        }

    # Filter out completely unrelated zero-score chunks when positive matches exist
    relevant_sources = [s for s in sources if s["score"] > 0.0]
    context_block = "\n\n".join(
        f"[Source: {s['document_name']} | Chunk #{s['chunk_index']} | Score: {s['score']}]\n{s['excerpt']}"
        for s in relevant_sources
    )

    top_source = relevant_sources[0]
    fallback_answer = (
        f"[Demo Mode — Grounded RAG Excerpt]\n"
        f"Based on '{top_source['document_name']}' (Chunk #{top_source['chunk_index']}, similarity {top_source['score']}):\n\n"
        f"\"{top_source['excerpt']}\"\n\n"
        f"({len(relevant_sources)} matching source chunk(s) attached below. Add an LLM API key in .env for synthesized prose answers.)"
    )

    system_prompt = (
        "You are a Retrieval-Augmented Generation (RAG) assistant for JDCOEM EventPulse AI. "
        "Answer the user's question using ONLY the retrieved document excerpts below. "
        "Cite the source document name in your answer. If the excerpts do not contain the answer, say so honestly."
    )
    user_prompt = f"Retrieved Document Context:\n{context_block}\n\nQuestion: {clean_q}"

    llm_res = generate_llm_response(system_prompt, user_prompt, fallback_answer)

    db.session.add(
        AIConversation(
            user_id=user.id if user else None,
            session_type="rag_chat",
            prompt=clean_q,
            response=llm_res.text,
            sources_json=json.dumps(relevant_sources),
            provider_used=llm_res.provider_used,
            is_demo_mode=llm_res.is_demo_mode,
        )
    )
    db.session.commit()

    return {
        "answer": llm_res.text,
        "sources": relevant_sources,
        "provider_used": llm_res.provider_used,
        "is_demo_mode": llm_res.is_demo_mode,
        "notice": llm_res.notice,
    }
