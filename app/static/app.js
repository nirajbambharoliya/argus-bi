const form = document.getElementById("report-form");
const submitBtn = document.getElementById("submit-btn");
const refreshBtn = document.getElementById("refresh-btn");
const reportList = document.getElementById("report-list");
const detailPanel = document.getElementById("detail-panel");
const toast = document.getElementById("toast");

let selectedId = null;
let pollTimer = null;
let reports = [];

function showToast(message, isError = false) {
  toast.textContent = message;
  toast.hidden = false;
  toast.classList.toggle("error", isError);
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => {
    toast.hidden = true;
  }, 4000);
}

function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function statusClass(status) {
  return `status status-${status}`;
}

function isInProgress(status) {
  return status === "pending" || status === "processing";
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : "Request failed");
  }

  if (response.status === 204) return null;
  return response.json();
}

function renderReportList() {
  if (!reports.length) {
    reportList.innerHTML = '<li class="empty-state">No reports yet.</li>';
    return;
  }

  reportList.innerHTML = reports
    .map(
      (report) => `
    <li class="report-item ${report.id === selectedId ? "active" : ""}" data-id="${report.id}">
      <div class="report-item-top">
        <span class="report-company">${escapeHtml(report.company)}</span>
        <span class="${statusClass(report.status)}">${report.status}</span>
      </div>
      <p class="report-query">${escapeHtml(report.query)}</p>
      <div class="report-meta">${formatDate(report.created_at)}</div>
    </li>
  `
    )
    .join("");

  reportList.querySelectorAll(".report-item").forEach((item) => {
    item.addEventListener("click", () => selectReport(item.dataset.id));
  });
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function renderDetail(report) {
  const confidence =
    report.confidence_score != null
      ? `<span><strong>Confidence</strong> ${(report.confidence_score * 100).toFixed(0)}%</span>`
      : "";

  let body = "";

  if (isInProgress(report.status)) {
    body = `
      <div class="loading-indicator">
        <div class="spinner"></div>
        <span>Generating report… this usually takes a few seconds.</span>
      </div>
    `;
  } else if (report.status === "failed") {
    body = `<div class="error-box">${escapeHtml(report.error_message || "Report generation failed.")}</div>`;
  } else if (report.content) {
    body = `<div class="markdown-body">${marked.parse(report.content)}</div>`;
  } else {
    body = '<p class="empty-state">No content available.</p>';
  }

  detailPanel.innerHTML = `
    <div class="detail-header">
      <h2>${escapeHtml(report.company)}</h2>
      <p class="detail-query">${escapeHtml(report.query)}</p>
      <div class="detail-meta">
        <span class="${statusClass(report.status)}">${report.status}</span>
        ${confidence}
        <span><strong>Created</strong> ${formatDate(report.created_at)}</span>
      </div>
    </div>
    ${body}
  `;
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

function startPolling(reportId) {
  stopPolling();
  pollTimer = setInterval(async () => {
    try {
      const report = await api(`/reports/${reportId}`);
      updateReportInList(report);
      if (report.id === selectedId) {
        renderDetail(report);
      }
      if (!isInProgress(report.status)) {
        stopPolling();
      }
    } catch (err) {
      stopPolling();
      showToast(err.message, true);
    }
  }, 2500);
}

function updateReportInList(report) {
  const index = reports.findIndex((r) => r.id === report.id);
  if (index >= 0) {
    reports[index] = report;
  } else {
    reports.unshift(report);
  }
  renderReportList();
}

async function loadReports() {
  const data = await api("/reports?limit=30");
  reports = data.items;
  renderReportList();
}

async function selectReport(reportId) {
  selectedId = reportId;
  renderReportList();

  try {
    const report = await api(`/reports/${reportId}`);
    updateReportInList(report);
    renderDetail(report);

    if (isInProgress(report.status)) {
      startPolling(reportId);
    } else {
      stopPolling();
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const company = form.company.value.trim();
  const query = form.query.value.trim();
  if (!company || query.length < 3) return;

  submitBtn.disabled = true;
  submitBtn.textContent = "Submitting…";

  try {
    const report = await api("/reports", {
      method: "POST",
      body: JSON.stringify({ company, query }),
    });

    reports.unshift(report);
    selectedId = report.id;
    renderReportList();
    renderDetail(report);
    startPolling(report.id);
    form.reset();
    showToast("Report queued — generating now.");
  } catch (err) {
    showToast(err.message, true);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Generate report";
  }
});

refreshBtn.addEventListener("click", async () => {
  try {
    await loadReports();
    if (selectedId) {
      const stillExists = reports.some((r) => r.id === selectedId);
      if (!stillExists) {
        selectedId = null;
        detailPanel.innerHTML =
          '<div class="empty-detail"><p>Select a report or create a new one to get started.</p></div>';
        stopPolling();
      }
    }
  } catch (err) {
    showToast(err.message, true);
  }
});

loadReports().catch((err) => {
  reportList.innerHTML = `<li class="empty-state">${escapeHtml(err.message)}</li>`;
  showToast(err.message, true);
});
