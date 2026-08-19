import axios from "axios";

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const client = axios.create({ baseURL: BASE_URL });

export const api = {
  extractFromText: (text) => client.post("/api/complaints/extract", { text }).then((r) => r.data),

  extractFromFile: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return client
      .post("/api/complaints/extract-file", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },

  saveComplaint: (payload) => client.post("/api/complaints", payload).then((r) => r.data),

  listComplaints: () => client.get("/api/complaints").then((r) => r.data),

  askCopilot: (payload) => client.post("/api/chat", payload).then((r) => r.data),
};
