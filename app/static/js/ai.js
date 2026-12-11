function appendBubble(containerId, text, isUser = false, extraHtml = "") {
  const win = document.getElementById(containerId);
  if (!win) return;
  const bubble = document.createElement("div");
  bubble.className = `chat-bubble ${isUser ? "chat-bubble-user" : "chat-bubble-ai"}`;
  bubble.innerHTML = `<div>${escapeHtml(text)}</div>${extraHtml}`;
  win.appendChild(bubble);
  win.scrollTop = win.scrollHeight;
}

async function loadAiStatus() {
  const badge = document.getElementById("aiProviderBadge");
  if (!badge) return;
  try {
    const status = await apiFetch("/api/ai/status");
    if (status.is_demo_mode) {
      badge.innerHTML = `<span class="badge badge-soft-warning px-3 py-2"><i class="bi bi-info-circle me-1"></i>Demo Mode (No API Key Configured)</span>`;
    } else {
      badge.innerHTML = `<span class="badge badge-soft-success px-3 py-2"><i class="bi bi-lightning-charge me-1"></i>Live AI: ${escapeHtml(status.provider)} (${escapeHtml(status.model)})</span>`;
    }
  } catch {
    badge.innerHTML = `<span class="badge badge-soft-secondary px-3 py-2">Status Unavailable</span>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadAiStatus();
  if (!getToken()) {
    document.getElementById("aiAuthWarning")?.classList.remove("d-none");
  }

  document.getElementById("assistantChatForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("assistantInput");
    const q = input.value.trim();
    if (!q) return;
    appendBubble("assistantChatWindow", q, true);
    input.value = "";
    try {
      const data = await apiFetch("/api/ai/chat", {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });
      const meta = `<div class="mt-2 pt-1 border-top small text-muted">Provider: <code>${escapeHtml(data.provider_used)}</code>${data.is_demo_mode ? " (Demo Mode)" : ""}</div>`;
      appendBubble("assistantChatWindow", data.answer, false, meta);
    } catch (err) {
      appendBubble("assistantChatWindow", `Error: ${err.message}`, false);
    }
  });

  document.getElementById("recommendForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const box = document.getElementById("recommendResults");
    const interests = document.getElementById("recommendInterestsInput").value.trim();
    box.innerHTML = "Matching events...";
    try {
      const data = await apiFetch("/api/ai/recommend-events", {
        method: "POST",
        body: JSON.stringify({ interests }),
      });
      const recs = data.recommendations || [];
      if (!recs.length) {
        box.innerHTML = `<div class="text-muted">No upcoming events matched.</div>`;
        return;
      }
      box.innerHTML = recs.map((r) => `
        <div class="border rounded-3 p-2">
          <div class="d-flex justify-content-between">
            <a href="/events/${r.event.id}" class="fw-semibold text-decoration-none">${escapeHtml(r.event.title)}</a>
            <span class="badge badge-soft-primary">${r.match_score}</span>
          </div>
          <div class="text-muted mt-1">${escapeHtml(r.reason)}</div>
        </div>
      `).join("");
    } catch (err) {
      box.innerHTML = `<div class="text-danger">${escapeHtml(err.message)}</div>`;
    }
  });

  document.getElementById("descGenForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const out = document.getElementById("genOutputBox");
    out.innerHTML = "Generating...";
    try {
      const data = await apiFetch("/api/ai/generate-description", {
        method: "POST",
        body: JSON.stringify({
          title: document.getElementById("genTitle").value,
          category: document.getElementById("genCategory").value,
          location: document.getElementById("genLocation").value,
          highlights: document.getElementById("genHighlights").value,
        }),
      });
      const tags = (data.suggested_tags || [])
        .map((t) => `<span class="badge badge-soft-primary me-1">#${escapeHtml(t)}</span>`)
        .join("");
      out.innerHTML = `
        <div class="mb-2">
          <span class="badge ${data.is_demo_mode ? "badge-soft-warning" : "badge-soft-success"}">
            ${data.is_demo_mode ? "Demo Mode" : "Live LLM"} (${escapeHtml(data.provider_used)})
          </span>
        </div>
        <p class="text-dark" style="white-space: pre-line;">${escapeHtml(data.description)}</p>
        <div class="mt-3"><strong>Suggested Tags:</strong> ${tags}</div>
        <div class="mt-2"><strong>Suggested Category:</strong> ${escapeHtml(data.suggested_category?.name || "N/A")}</div>
      `;
    } catch (err) {
      out.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
    }
  });

  loadRagDocuments();

  document.getElementById("ragUploadForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fileInput = document.getElementById("ragFileInput");
    if (!fileInput.files.length) return;
    const formData = new FormData();
    formData.append("file", fileInput.files[0]);
    try {
      const data = await apiFetch("/api/rag/upload", {
        method: "POST",
        body: formData,
      });
      showToast(`Indexed '${data.document.original_name}' (${data.document.chunk_count} chunks)`);
      fileInput.value = "";
      loadRagDocuments();
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  document.getElementById("ragChatForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("ragInput");
    const q = input.value.trim();
    if (!q) return;
    appendBubble("ragChatWindow", q, true);
    input.value = "";
    try {
      const data = await apiFetch("/api/rag/chat", {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });
      const sourcesHtml = (data.sources || []).length
        ? `<div class="mt-2 pt-2 border-top small">
             <strong>Cited Sources:</strong>
             ${data.sources.map((s) => `<div class="text-muted">&bull; ${escapeHtml(s.document_name)} (Chunk #${s.chunk_index}, score ${s.score})</div>`).join("")}
           </div>`
        : "";
      appendBubble("ragChatWindow", data.answer, false, sourcesHtml);
    } catch (err) {
      appendBubble("ragChatWindow", `Error: ${err.message}`, false);
    }
  });
});

async function loadRagDocuments() {
  const listEl = document.getElementById("ragDocsList");
  if (!listEl || !getToken()) {
    if (listEl) listEl.innerHTML = `<div class="text-muted">Sign in to view and upload RAG documents.</div>`;
    return;
  }
  try {
    const data = await apiFetch("/api/rag/documents");
    const docs = data.documents || [];
    if (!docs.length) {
      listEl.innerHTML = `<div class="text-muted">No documents indexed yet. Upload a .pdf, .txt, or .md file above.</div>`;
      return;
    }
    listEl.innerHTML = docs.map((d) => `
      <div class="border rounded-3 p-2 d-flex justify-content-between align-items-center">
        <div class="text-truncate me-2">
          <div class="fw-semibold text-truncate">${escapeHtml(d.original_name)}</div>
          <div class="text-muted">${escapeHtml(d.file_type.toUpperCase())} &middot; ${d.chunk_count} chunks</div>
        </div>
        <button class="btn btn-outline-danger btn-sm" onclick="deleteRagDoc(${d.id})" title="Delete">
          <i class="bi bi-trash"></i>
        </button>
      </div>
    `).join("");
  } catch (err) {
    listEl.innerHTML = `<div class="text-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function deleteRagDoc(docId) {
  try {
    await apiFetch(`/api/rag/documents/${docId}`, { method: "DELETE" });
    showToast("Document deleted and FAISS index updated.");
    loadRagDocuments();
  } catch (err) {
    showToast(err.message, "danger");
  }
}
