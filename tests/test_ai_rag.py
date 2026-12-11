import io


def test_ai_endpoint_validation(client, student_headers):
    # Empty title must fail validation cleanly
    bad_resp = client.post(
        "/api/ai/generate-description",
        headers=student_headers,
        json={"title": ""},
    )
    assert bad_resp.status_code == 400

    # Valid AI generation works cleanly in Demo Mode when no API key is configured
    ok_resp = client.post(
        "/api/ai/generate-description",
        headers=student_headers,
        json={"title": "Agentic AI Bootcamp", "highlights": "RAG and MCP"},
    )
    assert ok_resp.status_code == 200
    data = ok_resp.get_json()
    assert data["description"]
    assert "RAG" in data["suggested_tags"]

    # Event recommendations return ranked results
    rec_resp = client.post(
        "/api/ai/recommend-events",
        headers=student_headers,
        json={"interests": "RAG Python"},
    )
    assert rec_resp.status_code == 200
    assert len(rec_resp.get_json()["recommendations"]) >= 1


def test_document_upload_validation_and_rag_chat(client, student_headers):
    # Reject disallowed executable file extension
    bad_upload = client.post(
        "/api/rag/upload",
        headers=student_headers,
        data={"file": (io.BytesIO(b"binary"), "bad.exe")},
        content_type="multipart/form-data",
    )
    assert bad_upload.status_code == 400

    # Reject empty text file
    empty_upload = client.post(
        "/api/rag/upload",
        headers=student_headers,
        data={"file": (io.BytesIO(b"   "), "empty.txt")},
        content_type="multipart/form-data",
    )
    assert empty_upload.status_code == 400

    # Upload valid guidelines text document and query via FAISS RAG
    doc_content = (
        b"JDCOEM Hackathon Rules: Teams must have 1 to 4 students. "
        b"Bring your college ID card and JDEMS confirmation code to Auditorium Block A."
    )
    ok_upload = client.post(
        "/api/rag/upload",
        headers=student_headers,
        data={"file": (io.BytesIO(doc_content), "guidelines.txt")},
        content_type="multipart/form-data",
    )
    assert ok_upload.status_code == 201
    doc_id = ok_upload.get_json()["document"]["id"]

    rag_resp = client.post(
        "/api/rag/chat",
        headers=student_headers,
        json={"question": "How many students can be in a hackathon team?"},
    )
    assert rag_resp.status_code == 200
    rag_data = rag_resp.get_json()
    assert len(rag_data["sources"]) >= 1
    assert rag_data["sources"][0]["document_name"] == "guidelines.txt"
    assert "1 to 4" in rag_data["answer"]

    # Cleanup uploaded doc
    del_resp = client.delete(f"/api/rag/documents/{doc_id}", headers=student_headers)
    assert del_resp.status_code == 200
