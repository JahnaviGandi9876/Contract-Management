const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed with status ${response.status}`);
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}

export function fetchContracts(statusFilter = "") {
  const query = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  return request(`/api/contracts${query}`);
}

export function createContract(payload) {
  return request("/api/contracts", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateContract(id, payload) {
  return request(`/api/contracts/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteContract(id) {
  return request(`/api/contracts/${id}`, {
    method: "DELETE",
  });
}
