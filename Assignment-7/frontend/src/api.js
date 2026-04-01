const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";
const API_KEY =
  import.meta.env.VITE_API_KEY || "homematch-api-key-2024-production";

/**
 * Default request configuration with API key header.
 * @type {RequestInit}
 */
const defaultConfig = {
  headers: {
    "Content-Type": "application/json",
    "X-API-Key": API_KEY,
  },
};

/**
 * Handle API response with proper error handling.
 * @param {Response} response - Fetch API response
 * @returns {Promise<any>} - Parsed JSON response
 * @throws {Error} - Throws error for non-OK responses
 */
async function handleResponse(response) {
  if (!response.ok) {
    let errorMessage = "Request failed";
    try {
      const errorData = await response.json();
      errorMessage = errorData.detail || errorMessage;
    } catch {
      const text = await response.text();
      errorMessage = text || errorMessage;
    }
    throw new Error(errorMessage);
  }
  return response.json();
}

/**
 * Fetch property recommendations from the API.
 * @param {Object} payload - Buyer request payload
 * @param {string} payload.message - Buyer's natural language query
 * @param {number} [payload.budget] - Budget in INR
 * @param {number} [payload.min_bedrooms] - Minimum bedrooms required
 * @param {string} [payload.preferred_locality] - Preferred location
 * @param {string} [payload.property_type] - Property type (apartment, villa, studio)
 * @param {string[]} [payload.must_haves] - Required amenities
 * @returns {Promise<Object>} - Recommendation response with summary and property matches
 * @throws {Error} - Throws error if request fails
 */
export async function fetchRecommendations(payload) {
  const response = await fetch(`${API_BASE}/api/recommend`, {
    method: "POST",
    ...defaultConfig,
    body: JSON.stringify(payload),
  });

  return handleResponse(response);
}

/**
 * Fetch all available properties from the API.
 * @returns {Promise<Array>} - List of properties
 * @throws {Error} - Throws error if request fails
 */
export async function fetchProperties() {
  const response = await fetch(`${API_BASE}/api/properties`, {
    method: "GET",
    ...defaultConfig,
  });

  return handleResponse(response);
}

/**
 * Check API health status.
 * @returns {Promise<Object>} - Health status response
 * @throws {Error} - Throws error if request fails
 */
export async function checkHealth() {
  const response = await fetch(`${API_BASE}/health`, {
    method: "GET",
  });

  return handleResponse(response);
}
