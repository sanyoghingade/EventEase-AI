function statusBadge(status) {
  const map = {
    upcoming: "badge-soft-primary",
    ongoing: "badge-soft-success",
    completed: "badge-soft-secondary",
    cancelled: "badge-soft-warning",
  };
  const cls = map[status] || "badge-soft-secondary";
  return `<span class="badge ${cls} text-capitalize">${escapeHtml(status)}</span>`;
}

function renderEventCard(ev) {
  const pct = ev.capacity > 0 ? Math.min(100, Math.round((ev.registered_count / ev.capacity) * 100)) : 0;
  const catName = ev.category ? ev.category.name : "Event";
  const banner = ev.image_url
    ? `<img src="${escapeHtml(ev.image_url)}" alt="${escapeHtml(ev.title)}" class="event-banner">`
    : `<div class="event-banner-placeholder"><i class="bi bi-calendar2-event"></i></div>`;

  return `
    <div class="col-md-6 col-lg-4">
      <div class="card-saas card-saas-hover h-100 d-flex flex-column">
        ${banner}
        <div class="p-4 d-flex flex-column flex-grow-1">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <span class="badge badge-soft-primary">${escapeHtml(catName)}</span>
            ${statusBadge(ev.status)}
          </div>
          <h3 class="h5 fw-bold mb-2">${escapeHtml(ev.title)}</h3>
          <p class="small text-muted flex-grow-1 mb-3">
            ${escapeHtml((ev.description || "").slice(0, 120))}${(ev.description || "").length > 120 ? "..." : ""}
          </p>
          <div class="small text-muted mb-3">
            <div><i class="bi bi-calendar3 me-2 text-primary"></i>${escapeHtml(ev.event_date)} &middot; ${escapeHtml(ev.start_time)}</div>
            <div><i class="bi bi-geo-alt me-2 text-primary"></i>${escapeHtml(ev.location)}</div>
          </div>
          <div class="mb-3">
            <div class="d-flex justify-content-between small mb-1">
              <span class="text-muted">Seats filled</span>
              <span class="fw-semibold">${ev.registered_count} / ${ev.capacity}</span>
            </div>
            <div class="progress" style="height: 6px;">
              <div class="progress-bar bg-primary" style="width: ${pct}%"></div>
            </div>
          </div>
          <a href="/events/${ev.id}" class="btn btn-outline-primary w-100 fw-medium">
            View Details &amp; Register
          </a>
        </div>
      </div>
    </div>
  `;
}

async function loadFeaturedEvents(containerId, limit = 3) {
  const container = document.getElementById(containerId);
  if (!container) return;
  try {
    const data = await apiFetch("/api/events?status=upcoming");
    const items = (data.events || []).slice(0, limit);
    if (!items.length) {
      container.innerHTML = `<div class="col-12 text-center py-4 text-muted">No upcoming events found.</div>`;
      return;
    }
    container.innerHTML = items.map(renderEventCard).join("");
  } catch (err) {
    container.innerHTML = `<div class="col-12 alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function loadCategoryOptions(selectId) {
  const select = document.getElementById(selectId);
  if (!select) return;
  try {
    const data = await apiFetch("/api/categories");
    (data.categories || []).forEach((cat) => {
      const opt = document.createElement("option");
      opt.value = cat.id;
      opt.textContent = cat.name;
      select.appendChild(opt);
    });
  } catch (err) {
    console.error("Failed loading categories", err);
  }
}

async function loadEventsCatalog() {
  const grid = document.getElementById("eventsCatalogGrid");
  if (!grid) return;

  const params = new URLSearchParams();
  const search = document.getElementById("filterSearch")?.value.trim();
  const categoryId = document.getElementById("filterCategory")?.value;
  const status = document.getElementById("filterStatus")?.value;

  if (search) params.set("search", search);
  if (categoryId) params.set("category_id", categoryId);
  if (status) params.set("status", status);

  grid.innerHTML = `<div class="col-12 text-center py-5 text-muted">Loading events...</div>`;
  try {
    const data = await apiFetch(`/api/events?${params.toString()}`);
    const events = data.events || [];
    const countEl = document.getElementById("eventsCountLabel");
    if (countEl) countEl.textContent = `${events.length} event(s) found`;

    if (!events.length) {
      grid.innerHTML = `<div class="col-12 text-center py-5 text-muted">No events match your filters.</div>`;
      return;
    }
    grid.innerHTML = events.map(renderEventCard).join("");
  } catch (err) {
    grid.innerHTML = `<div class="col-12 alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function loadEventDetail(eventId) {
  const host = document.getElementById("eventDetailContainer");
  if (!host) return;
  try {
    const data = await apiFetch(`/api/events/${eventId}`);
    const ev = data.event;
    const tagsHtml = (ev.tags || [])
      .map((t) => `<span class="badge bg-light text-dark border me-1">#${escapeHtml(t)}</span>`)
      .join("");

    let actionBtn = "";
    if (!getToken()) {
      actionBtn = `<a href="/login" class="btn btn-primary btn-lg w-100">Sign in to Register</a>`;
    } else if (ev.is_registered) {
      actionBtn = `
        <div class="alert alert-success py-2 mb-2 small"><i class="bi bi-check-circle me-1"></i>You are registered for this event!</div>
        <button class="btn btn-outline-danger w-100" onclick="cancelDetailRegistration(${ev.my_registration_id}, ${ev.id})">
          Cancel Registration
        </button>
      `;
    } else if (ev.is_full) {
      actionBtn = `<button class="btn btn-secondary btn-lg w-100" disabled>Event Full</button>`;
    } else if (ev.status !== "upcoming" && ev.status !== "ongoing") {
      actionBtn = `<button class="btn btn-secondary btn-lg w-100" disabled>Registration Closed (${escapeHtml(ev.status)})</button>`;
    } else {
      actionBtn = `
        <div class="mb-2">
          <input type="text" id="regNotesInput" class="form-control" placeholder="Optional note (e.g. team name or dietary note)">
        </div>
        <button class="btn btn-primary btn-lg w-100" onclick="registerForDetailEvent(${ev.id})">
          <i class="bi bi-ticket-perforated me-2"></i>Confirm Registration
        </button>
      `;
    }

    host.innerHTML = `
      <div class="row g-4">
        <div class="col-lg-8">
          <div class="card-saas p-4 p-md-5">
            <div class="d-flex flex-wrap gap-2 align-items-center mb-3">
              <span class="badge badge-soft-primary">${escapeHtml(ev.category?.name || "Event")}</span>
              ${statusBadge(ev.status)}
            </div>
            <h1 class="h2 fw-bold mb-3">${escapeHtml(ev.title)}</h1>
            ${ev.image_url ? `<img src="${escapeHtml(ev.image_url)}" class="img-fluid rounded-3 mb-4" style="max-height:360px;width:100%;object-fit:cover;" alt="${escapeHtml(ev.title)}">` : ""}
            <h5 class="fw-semibold mb-2">About This Event</h5>
            <p class="text-muted" style="white-space: pre-line;">${escapeHtml(ev.description)}</p>
            <div class="mt-4">${tagsHtml}</div>
          </div>
        </div>
        <div class="col-lg-4">
          <div class="card-saas p-4">
            <h5 class="fw-bold mb-3">Event Schedule &amp; Booking</h5>
            <ul class="list-unstyled small text-muted mb-4">
              <li class="mb-2"><i class="bi bi-calendar-event text-primary me-2"></i><strong>Date:</strong> ${escapeHtml(ev.event_date)}</li>
              <li class="mb-2"><i class="bi bi-clock text-primary me-2"></i><strong>Time:</strong> ${escapeHtml(ev.start_time)}${ev.end_time ? " - " + escapeHtml(ev.end_time) : ""}</li>
              <li class="mb-2"><i class="bi bi-geo-alt text-primary me-2"></i><strong>Venue:</strong> ${escapeHtml(ev.location)}</li>
              <li class="mb-2"><i class="bi bi-people text-primary me-2"></i><strong>Capacity:</strong> ${ev.registered_count} / ${ev.capacity} (${ev.available_seats} seats left)</li>
            </ul>
            ${actionBtn}
          </div>
        </div>
      </div>
    `;
  } catch (err) {
    host.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function registerForDetailEvent(eventId) {
  const notes = document.getElementById("regNotesInput")?.value || "";
  try {
    const data = await apiFetch(`/api/events/${eventId}/register`, {
      method: "POST",
      body: JSON.stringify({ notes }),
    });
    showToast(`Confirmed! Code: ${data.registration.confirmation_code}`);
    loadEventDetail(eventId);
  } catch (err) {
    showToast(err.message, "danger");
  }
}

async function cancelDetailRegistration(regId, eventId) {
  try {
    await apiFetch(`/api/registrations/${regId}`, { method: "DELETE" });
    showToast("Registration cancelled.");
    loadEventDetail(eventId);
  } catch (err) {
    showToast(err.message, "danger");
  }
}
