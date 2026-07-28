import { useState, useCallback, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";

const USER_KEY = "awali_user";

export function useAuth() {
  const navigate = useNavigate();
  const [user, setUser] = useState(() => {
    try {
      const stored = localStorage.getItem(USER_KEY);
      return stored ? JSON.parse(stored) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user?.id_user) return;

    let cancelled = false;

    async function refreshUser() {
      try {
        const res = await api.getCurrentUser(user.id_user);
        if (cancelled) return;
        const userData = res.user;
        localStorage.setItem(USER_KEY, JSON.stringify(userData));
        setUser(userData);
      } catch (err) {
        console.error("Gagal refresh profil pengguna", err);
      }
    }

    refreshUser();

    return () => {
      cancelled = true;
    };
  }, [user?.id_user]);

  const login = useCallback(
    async (email, password) => {
      setLoading(true);
      setError("");
      try {
        const res = await api.login(email, password);
        const userData = res.user;
        localStorage.setItem(USER_KEY, JSON.stringify(userData));
        setUser(userData);
        if (userData.role === "admin") {
          navigate("/admin");
        } else {
          navigate("/chat");
        }
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    },
    [navigate],
  );

  const logout = useCallback(() => {
    localStorage.removeItem(USER_KEY);
    setUser(null);
    navigate("/login");
  }, [navigate]);

  return { user, login, logout, loading, error };
}
