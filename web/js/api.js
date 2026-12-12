// Cliente HTTP de la API de VozForge. Toda comunicación con el backend pasa por aquí.

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request(path, { method = "GET", json, form, signal } = {}) {
  const options = { method, signal, headers: {} };
  if (json !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(json);
  } else if (form) {
    options.body = form; // el navegador pone el boundary de multipart
  }

  let response;
  try {
    response = await fetch(path, options);
  } catch (err) {
    if (err.name === "AbortError") throw err;
    throw new ApiError("No se pudo conectar con el servidor. ¿Está corriendo?", 0, "network");
  }
  if (response.status === 204) return null;

  const isJson = response.headers.get("content-type")?.includes("application/json");
  const body = isJson ? await response.json() : await response.text();
  if (!response.ok) {
    const message = body?.error?.message || (typeof body === "string" && body) || `Error ${response.status}`;
    throw new ApiError(message, response.status, body?.error?.code);
  }
  return body;
}

export const api = {
  providers: () => request("/api/providers"),
  voices: (provider, { q, language, mine, limit } = {}, signal) => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (language) params.set("language", language);
    if (mine) params.set("mine", "true");
    if (limit) params.set("limit", String(limit));
    return request(`/api/providers/${encodeURIComponent(provider)}/voices?${params}`, { signal });
  },
  account: (provider) => request(`/api/providers/${encodeURIComponent(provider)}/account`),
  synthesize: (payload) => request("/api/tts", { method: "POST", json: payload }),
  history: (limit = 20, offset = 0) => request(`/api/generations?limit=${limit}&offset=${offset}`),
  deleteGeneration: (id) => request(`/api/generations/${id}`, { method: "DELETE" }),
  clonedVoices: () => request("/api/voices"),
  createClonedVoice: (form) => request("/api/voices", { method: "POST", form }),
  deleteClonedVoice: (id) => request(`/api/voices/${id}`, { method: "DELETE" }),
};
