import axios from "axios";

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000",
  headers: { "Content-Type": "application/json" },
});

export const getPlayers = () => client.get("/players").then((r) => r.data);

export const getStatus = () => client.get("/status").then((r) => r.data);

export const analyzeSquad = (data) =>
  client.post("/analyze-squad", data).then((r) => r.data);

export const optimizeTeam = (data) =>
  client.post("/optimize-team", data).then((r) => r.data);
