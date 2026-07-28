const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

export const api = {
  // Auth
  async login(email, password) {
    // Try admin login first
    let res = await fetch(`${BASE_URL}/admin/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: email, password }),
    });
    if (res.ok) return res.json();

    // Fallback to regular login
    res = await fetch(`${BASE_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Login gagal");
    }
    return res.json();
  },

  async getCurrentUser(user_id) {
    const res = await fetch(`${BASE_URL}/auth/user/${user_id}`);
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Gagal memuat profil pengguna");
    }
    return res.json();
  },

  // Upload KHS
  async uploadKhs(file) {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${BASE_URL}/khs/upload`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Upload gagal");
    }
    return res.json();
  },

  // Resume HITL
  async resumeChat({ session_id, user_id, tool_call_id, action }) {
    const res = await fetch(`${BASE_URL}/chat/resume`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id, user_id, tool_call_id, action }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Resume gagal");
    }
    return res.body; // SSE stream
  },

  // History Chat
  async getSessions(user_id) {
    const res = await fetch(`${BASE_URL}/chat/sessions?user_id=${user_id}`);
    if (!res.ok) throw new Error("Gagal memuat sesi chat");
    return res.json();
  },

  async getSessionMessages(session_id, user_id) {
    const res = await fetch(
      `${BASE_URL}/chat/sessions/${session_id}/messages?user_id=${user_id}`,
    );
    if (!res.ok) throw new Error("Gagal memuat histori pesan");
    return res.json();
  },

  async renameSession(session_id, user_id, title) {
    const res = await fetch(`${BASE_URL}/chat/sessions/${session_id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id, title }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Gagal mengganti nama chat");
    }
    return res.json();
  },

  async deleteSession(session_id, user_id) {
    const res = await fetch(
      `${BASE_URL}/chat/sessions/${session_id}?user_id=${user_id}`,
      {
        method: "DELETE",
      },
    );
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Gagal menghapus chat");
    }
    return res.json();
  },

  async updatePengumuman(id_pengumuman, { user_id, judul, isi_pengumuman, published_at }) {
    const res = await fetch(
      `${BASE_URL}/dashboard/pengumuman/${id_pengumuman}?user_id=${user_id}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ judul, isi_pengumuman, published_at }),
      },
    );
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Gagal memperbarui pengumuman");
    }
    return res.json();
  },

  // Get chat stream (returns ReadableStream)
  getChatStreamUrl(BASE) {
    return `${BASE}/chat/stream`;
  },

  CHAT_STREAM_URL: `${BASE_URL}/chat/stream`,
  BASE_URL,
};
