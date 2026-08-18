import axios from "axios";

export const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8015";

export const api = axios.create({ baseURL: `${API_BASE}/api` });

let refreshPromise = null;

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("banter.access");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const refresh = localStorage.getItem("banter.refresh");
    if (error.response?.status === 401 && refresh && original && !original._retry) {
      original._retry = true;
      try {
        refreshPromise =
          refreshPromise ||
          axios.post(`${API_BASE}/api/auth/token/refresh/`, { refresh });
        const { data } = await refreshPromise;
        refreshPromise = null;
        localStorage.setItem("banter.access", data.access);
        original.headers.Authorization = `Bearer ${data.access}`;
        return api(original);
      } catch (refreshError) {
        refreshPromise = null;
        localStorage.removeItem("banter.access");
        localStorage.removeItem("banter.refresh");
        window.location.href = "/login";
        return Promise.reject(refreshError);
      }
    }
    return Promise.reject(error);
  }
);
