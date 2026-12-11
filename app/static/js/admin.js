let categoryChartInstance = null;
let registrationsChartInstance = null;

async function initAdminConsole() {
  const user = getStoredUser();
  if (!getToken() || !user || user.role !== "admin") {
    document.getElementById("adminAccessNotice")?.classList.remove("d-none");
    document.getElementById("openCreateEventBtn")?.classList.add("d-none");
    return;
  }
  document.getElementById("adminDashboardRoot")?.classList.remove("d-none");
  await loadAdminCategories();
  await Promise.all([loadDashboardSummary(), loadAnalyticsCharts(), loadAdminEvents(), loadAdminUsers(), loadAdminRegistrations()]);
}

async function loadAdminCategories() {
  const select = document.getElementById("evCategory");
  if (!select) return;
  select.innerHTML = "";
  const data = await apiFetch("/api/categories");
  (data.categories || []).forEach((c) => {
    const opt = document.createElement("option");
    opt.value = c.id;
    opt.textContent = c.name;
    select.appendChild(opt);
  });
}

async function loadDashboardSummary() {
  const data = await apiFetch("/api/admin/dashboard");
  const s = data.summary;
  document.getElementById("kpiUsers").textContent = s.total_users;
  document.getElementById("kpiEvents").textContent = s.total_events;
  document.getElementById("kpiRegs").textContent = s.total_registrations;
  document.getElementById("kpiUpcoming").textContent = s.upcoming_events;
  document.getElementById("kpiCompleted").textContent = s.completed_events;
}

async function loadAnalyticsCharts() {
  const data = await apiFetch("/api/admin/analytics");

  const catLabels = data.events_by_category.map((x) => x.category);
  const catCounts = data.events_by_category.map((x) => x.count);
  const catColors = data.events_by_category.map((x) => x.color_hex || "#4F46E5");

  if (categoryChartInstance) categoryChartInstance.destroy();
  categoryChartInstance = new Chart(document.getElementById("categoryChart"), {
    type: "doughnut",
    data: {
      labels: catLabels,
      datasets: [{ data: catCounts, backgroundColor: catColors }],
    },
    options: { plugins: { legend: { position: "bottom" } } },
  });

  const evLabels = data.registrations_by_event.map((x) =>
    x.title.length > 22 ? x.title.slice(0, 22) + "..." : x.title
  );
  const evReg = data.registrations_by_event.map((x) => x.registered);
  const evCap = data.registrations_by_event.map((x) => x.capacity);

  if (registrationsChartInstance) registrationsChartInstance.destroy();
  registrationsChartInstance = new Chart(document.getElementById("registrationsChart"), {
    type: "bar",
    data: {
      labels: evLabels,
      datasets: [
        { label: "Confirmed", data: evReg, backgroundColor: "#4F46E5" },
        { label: "Capacity", data: evCap, backgroundColor: "#CBD5E1" },
      ],
    },
    options: {
      responsive: true,
      scales: { y: { beginAtZero: true } },
    },
  });
}

async function loadAdminEvents() {
  const data = await apiFetch("/api/events");
  const tbody = document.getElementById("adminEventsBody");
  tbody.innerHTML = (data.events || []).map((ev) => `
    <tr>
      <td class="fw-semibold">${escapeHtml(ev.title)}</td>
      <td>${escapeHtml(ev.category?.name || "-")}</td>
      <td>${escapeHtml(ev.event_date)} ${escapeHtml(ev.start_time)}</td>
      <td>${ev.registered_count} / ${ev.capacity}</td>
      <td><span class="badge badge-soft-primary text-capitalize">${escapeHtml(ev.status)}</span></td>
      <td class="text-end">
        <button class="btn btn-outline-primary btn-sm me-1" onclick='openEditEvent(${JSON.stringify(ev)})'>Edit</button>
        <button class="btn btn-outline-danger btn-sm" onclick="adminDeleteEvent(${ev.id})">Delete</button>
      </td>
    </tr>
  `).join("");
}

async function loadAdminUsers() {
  const data = await apiFetch("/api/admin/users");
  const tbody = document.getElementById("adminUsersBody");
  tbody.innerHTML = (data.users || []).map((u) => `
    <tr>
      <td class="fw-semibold">${escapeHtml(u.full_name)}</td>
      <td>${escapeHtml(u.email)}</td>
      <td>${escapeHtml(u.department || "-")}</td>
      <td><span class="badge ${u.role === "admin" ? "badge-soft-primary" : "badge-soft-secondary"}">${escapeHtml(u.role)}</span></td>
      <td>${u.is_active ? '<span class="badge badge-soft-success">Active</span>' : '<span class="badge badge-soft-warning">Inactive</span>'}</td>
      <td>${u.registration_count}</td>
      <td class="text-end">
        <button class="btn btn-outline-secondary btn-sm" onclick="toggleUserActive(${u.id}, ${!u.is_active})">
          ${u.is_active ? "Deactivate" : "Activate"}
        </button>
      </td>
    </tr>
  `).join("");
}

async function loadAdminRegistrations() {
  const data = await apiFetch("/api/admin/registrations");
  const tbody = document.getElementById("adminRegsBody");
  tbody.innerHTML = (data.registrations || []).map((r) => `
    <tr>
      <td><code>${escapeHtml(r.confirmation_code)}</code></td>
      <td>${escapeHtml(r.user?.full_name || "")} (${escapeHtml(r.user?.email || "")})</td>
      <td>${escapeHtml(r.event?.title || "")}</td>
      <td><span class="badge ${r.status === "confirmed" ? "badge-soft-success" : "badge-soft-warning"}">${escapeHtml(r.status)}</span></td>
      <td class="text-end">
        ${r.status === "confirmed" ? `<button class="btn btn-outline-danger btn-sm" onclick="adminCancelReg(${r.id})">Cancel</button>` : "-"}
      </td>
    </tr>
  `).join("");
}

function openEditEvent(ev) {
  document.getElementById("eventModalTitle").textContent = "Edit Event";
  document.getElementById("evEditId").value = ev.id;
  document.getElementById("evTitle").value = ev.title;
  document.getElementById("evCategory").value = ev.category_id;
  document.getElementById("evDescription").value = ev.description;
  document.getElementById("evLocation").value = ev.location;
  document.getElementById("evDate").value = ev.event_date;
  document.getElementById("evStartTime").value = ev.start_time;
  document.getElementById("evCapacity").value = ev.capacity;
  document.getElementById("evStatus").value = ev.status;
  document.getElementById("evTags").value = (ev.tags || []).join(", ");
  new bootstrap.Modal(document.getElementById("createEventModal")).show();
}

async function adminDeleteEvent(eventId) {
  if (!confirm("Delete this event and its registrations?")) return;
  try {
    await apiFetch(`/api/events/${eventId}`, { method: "DELETE" });
    showToast("Event deleted.");
    initAdminConsole();
  } catch (err) {
    showToast(err.message, "danger");
  }
}

async function toggleUserActive(userId, nextState) {
  try {
    await apiFetch(`/api/admin/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: nextState }),
    });
    showToast("User status updated.");
    loadAdminUsers();
  } catch (err) {
    showToast(err.message, "danger");
  }
}

async function adminCancelReg(regId) {
  try {
    await apiFetch(`/api/registrations/${regId}`, { method: "DELETE" });
    showToast("Registration cancelled.");
    initAdminConsole();
  } catch (err) {
    showToast(err.message, "danger");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  initAdminConsole();

  document.getElementById("openCreateEventBtn")?.addEventListener("click", () => {
    document.getElementById("eventModalTitle").textContent = "Create New Event";
    document.getElementById("adminEventForm").reset();
    document.getElementById("evEditId").value = "";
  });

  document.getElementById("aiFillDescBtn")?.addEventListener("click", async () => {
    const title = document.getElementById("evTitle").value.trim();
    if (!title) {
      showToast("Enter an Event Title first.", "warning");
      return;
    }
    try {
      const catSel = document.getElementById("evCategory");
      const data = await apiFetch("/api/ai/generate-description", {
        method: "POST",
        body: JSON.stringify({
          title,
          category: catSel.options[catSel.selectedIndex]?.text || "",
          location: document.getElementById("evLocation").value,
        }),
      });
      document.getElementById("evDescription").value = data.description;
      document.getElementById("evTags").value = (data.suggested_tags || []).join(", ");
      showToast(`Generated (${data.is_demo_mode ? "Demo Mode" : data.provider_used}).`);
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  document.getElementById("adminEventForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const editId = document.getElementById("evEditId").value;
    const payload = {
      title: document.getElementById("evTitle").value,
      category_id: Number(document.getElementById("evCategory").value),
      description: document.getElementById("evDescription").value,
      location: document.getElementById("evLocation").value,
      event_date: document.getElementById("evDate").value,
      start_time: document.getElementById("evStartTime").value,
      capacity: Number(document.getElementById("evCapacity").value),
      status: document.getElementById("evStatus").value,
      tags: document.getElementById("evTags").value,
    };

    try {
      if (editId) {
        await apiFetch(`/api/events/${editId}`, { method: "PUT", body: JSON.stringify(payload) });
        showToast("Event updated!");
      } else {
        await apiFetch("/api/events", { method: "POST", body: JSON.stringify(payload) });
        showToast("Event created!");
      }
      bootstrap.Modal.getInstance(document.getElementById("createEventModal"))?.hide();
      initAdminConsole();
    } catch (err) {
      showToast(err.message, "danger");
    }
  });
});
