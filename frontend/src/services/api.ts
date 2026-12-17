
import axios from "axios";

export const API_URL =
  import.meta.env.VITE_API_URL ||
  (typeof window !== "undefined" &&
  (window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1")
    ? "http://127.0.0.1:8000"
    : "https://foram-food-project.onrender.com");

const api = axios.create({
  baseURL: API_URL,
});

// Attach the token belonging to the active account in this tab.
api.interceptors.request.use(
  (config) => {
    const activeRole = sessionStorage.getItem("active_role");

    const allowedRoles = [
      "customer",
      "admin",
      "restaurant",
      "delivery",
    ];

    let token: string | null = null;

    if (activeRole && allowedRoles.includes(activeRole)) {
      token = localStorage.getItem(`${activeRole}_token`);
    }

    // Support older sessions if no active role is available.
    if (!activeRole) {
      token = localStorage.getItem("smartfoodcourt_token");
    }

    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    } else {
      delete config.headers.Authorization;
    }

    return config;
  },
  (error) => Promise.reject(error)
);

export default api;
