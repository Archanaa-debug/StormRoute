import axios from "axios";

const API_BASE_URL =
    import.meta.env.VITE_API_BASE_URL ||
    "http://127.0.0.1:8000/api/";

const API = axios.create({
    baseURL: API_BASE_URL.endsWith("/")
        ? API_BASE_URL
        : `${API_BASE_URL}/`,
    headers: {
        "Content-Type": "application/json",
    },
});

export const checkBackendHealth = async () => {
    const response = await API.get("health/");
    return response.data;
};

export const analyzeTrip = async (tripData) => {
    const response = await API.post("trips/analyze/", tripData);
    return response.data;
};

export default API;