const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

export async function fetchRecommendations(payload) {
  const response = await fetch(`${API_BASE}/api/recommend`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || "Request failed");
  }

  return response.json();
}
