/**
 * API client helpers communicating with the FreshVision AI Flask backend.
 */

async function parseJsonResponse(response) {
  const text = await response.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { success: false, error: "Invalid JSON response from server." };
  }
  if (!response.ok || data.success === false) {
    const err = new Error(data.error || `Request failed with HTTP ${response.status}`);
    err.status = response.status;
    throw err;
  }
  return data;
}

export async function fetchDashboard() {
  const res = await fetch("/api/dashboard");
  return parseJsonResponse(res);
}

export async function predictProduceImage(file) {
  const formData = new FormData();
  formData.append("image", file);
  const res = await fetch("/api/predict", {
    method: "POST",
    body: formData,
    headers: { Accept: "application/json", "X-Requested-With": "XMLHttpRequest" },
  });
  return parseJsonResponse(res);
}

export async function fetchInspections({ q = "", condition = "all" } = {}) {
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (condition && condition !== "all") params.set("condition", condition);
  const query = params.toString();
  const res = await fetch(`/api/inspections${query ? `?${query}` : ""}`);
  return parseJsonResponse(res);
}

export async function fetchInspectionById(inspectionId) {
  const res = await fetch(`/api/inspections/${encodeURIComponent(inspectionId)}`);
  return parseJsonResponse(res);
}

export async function clearInspectionHistory() {
  const res = await fetch("/api/clear-history", {
    method: "POST",
    headers: { Accept: "application/json", "X-Requested-With": "XMLHttpRequest" },
  });
  return parseJsonResponse(res);
}

export async function fetchAboutInfo() {
  const res = await fetch("/api/about");
  return parseJsonResponse(res);
}
