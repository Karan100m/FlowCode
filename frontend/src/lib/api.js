import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

export const api = axios.create({
  baseURL: API,
  withCredentials: true,
});

export async function fetchMe() {
  const { data } = await api.get("/auth/me");
  return data;
}

export async function exchangeSession(session_id) {
  const { data } = await api.post("/auth/session", { session_id });
  return data;
}

export async function logout() {
  await api.post("/auth/logout");
}

export async function listProjects() {
  const { data } = await api.get("/projects");
  return data;
}

export async function createProject(payload) {
  const { data } = await api.post("/projects", payload);
  return data;
}

export async function getProject(id) {
  const { data } = await api.get(`/projects/${id}`);
  return data;
}

export async function updateProject(id, payload) {
  const { data } = await api.patch(`/projects/${id}`, payload);
  return data;
}

export async function deleteProject(id) {
  await api.delete(`/projects/${id}`);
}

export async function shareProject(id) {
  const { data } = await api.post(`/projects/${id}/share`);
  return data;
}

export async function getReplay(token) {
  const { data } = await api.get(`/replay/${token}`);
  return data;
}

export async function executeTrace({ language, code, demo, stdin }) {
  const { data } = await api.post("/execute", { language, code, demo, stdin });
  return data;
}

export async function listDemos() {
  const { data } = await api.get("/demos");
  return data;
}

export async function streamExplain({ language, code, line, line_text }, onChunk) {
  const res = await fetch(`${API}/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ language, code, line, line_text }),
  });
  if (!res.ok || !res.body) throw new Error(`Explain failed: ${res.status}`);
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    onChunk(dec.decode(value, { stream: true }));
  }
}
