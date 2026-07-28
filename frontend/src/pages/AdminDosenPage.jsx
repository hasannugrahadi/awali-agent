import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { FaBars, FaPlus, FaEdit, FaTrash, FaSearch } from "react-icons/fa";
import { useAuth } from "../hooks/useAuth";
import Sidebar from "../components/Sidebar";
import { api } from "../api/client";

export default function AdminDosenPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 768);
  const [dosenWali, setDosenWali] = useState([]);
  const [programStudi, setProgramStudi] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [formData, setFormData] = useState({
    nip: "",
    nama: "",
    email: "",
    id_program_studi: "",
    password: "",
  });

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [dosenRes, psRes] = await Promise.all([
        fetch(`${api.BASE_URL}/admin/dosen-wali`),
        fetch(`${api.BASE_URL}/admin/program-studi`),
      ]);
      const dosenData = await dosenRes.json();
      const psData = await psRes.json();
      setDosenWali(dosenData);
      setProgramStudi(psData);
    } catch (err) {
      console.error("Gagal load data", err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!user || user.role !== "admin") {
      navigate("/login");
      return;
    }

    const timer = setTimeout(() => {
      void fetchData();
    }, 0);

    return () => clearTimeout(timer);
  }, [user, navigate, fetchData]);

  const handleOpenForm = (item = null) => {
    if (item) {
      setEditingId(item.id_dosen_wali);
      setFormData({
        nip: item.nip,
        nama: item.nama,
        email: item.email,
        id_program_studi: item.id_program_studi,
        password: "",
      });
    } else {
      setEditingId(null);
      setFormData({
        nip: "",
        nama: "",
        email: "",
        id_program_studi: "",
        password: "",
      });
    }
    setShowForm(true);
  };

  const handleCloseForm = () => {
    setShowForm(false);
    setEditingId(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const url = editingId
        ? `${api.BASE_URL}/admin/dosen-wali/${editingId}`
        : `${api.BASE_URL}/admin/dosen-wali`;
      const method = editingId ? "PUT" : "POST";
      const payload = editingId
        ? {
            nip: formData.nip,
            nama: formData.nama,
            email: formData.email,
            id_program_studi: formData.id_program_studi,
          }
        : formData;

      const res = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Gagal menyimpan data.");
      }

      alert(
        editingId
          ? "Dosen wali berhasil diupdate."
          : "Dosen wali berhasil ditambahkan.",
      );
      handleCloseForm();
      fetchData();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Yakin ingin menghapus dosen wali ini?")) return;
    try {
      const res = await fetch(`${api.BASE_URL}/admin/dosen-wali/${id}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error("Gagal menghapus dosen wali.");
      alert("Dosen wali berhasil dihapus.");
      fetchData();
    } catch (err) {
      alert(err.message);
    }
  };

  const filteredDosenWali = dosenWali.filter(
    (d) =>
      d.nama.toLowerCase().includes(searchTerm.toLowerCase()) ||
      d.nip.toLowerCase().includes(searchTerm.toLowerCase()) ||
      d.email.toLowerCase().includes(searchTerm.toLowerCase()),
  );

  return (
    <div className="chat-layout">
      <Sidebar
        sessions={[]}
        currentSessionId={null}
        onNewChat={() => {}}
        onSelectSession={() => {}}
        onRenameSession={() => {}}
        onDeleteSession={() => {}}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        hideNewChat
      />

      <div className="chat-main bg-surface">
        <header className="chat-header">
          <button
            className="btn-icon"
            onClick={() => setSidebarOpen((prev) => !prev)}
          >
            <FaBars aria-hidden="true" />
          </button>
          <div className="chat-header-title">
            <span className="chat-header-name">{user?.nama || "Admin"}</span>
            <span className="chat-header-role">Admin - Dosen Wali</span>
          </div>
          <button className="btn btn--ghost btn--sm" onClick={logout}>
            Keluar
          </button>
        </header>

        <div className="dashboard-content">
          <div className="dashboard-header-text">
            <h2>Kelola Dosen Wali</h2>
            <p>Daftar lengkap dosen wali dengan fitur CRUD.</p>
          </div>

          <div style={{ display: "flex", gap: "12px", marginBottom: "20px" }}>
            <div style={{ flex: 1, position: "relative" }}>
              <input
                type="text"
                placeholder="Cari dosen wali (nama, NIP, email)..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                style={{
                  width: "100%",
                  paddingLeft: "44px",
                  paddingRight: "16px",
                  height: "48px",
                  borderRadius: "14px",
                  border: "1px solid rgba(148, 163, 184, 0.45)",
                  background: "#fff",
                  boxShadow: "0 1px 2px rgba(15, 23, 42, 0.04)",
                }}
              />
              <FaSearch
                style={{
                  position: "absolute",
                  left: "16px",
                  top: "50%",
                  transform: "translateY(-50%)",
                  color: "#94a3b8",
                }}
              />
            </div>
            <button
              className="btn btn--primary"
              onClick={() => handleOpenForm()}
            >
              <FaPlus /> Tambah Dosen Wali
            </button>
          </div>

          {showForm && (
            <div className="dashboard-card" style={{ marginBottom: "20px" }}>
              <h3>{editingId ? "Edit Dosen Wali" : "Tambah Dosen Wali"}</h3>
              <form
                onSubmit={handleSubmit}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "14px",
                }}
              >
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(2, 1fr)",
                    gap: "14px",
                  }}
                >
                  <div className="form-group">
                    <label>NIP</label>
                    <input
                      type="text"
                      value={formData.nip}
                      onChange={(e) =>
                        setFormData({ ...formData, nip: e.target.value })
                      }
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Nama</label>
                    <input
                      type="text"
                      value={formData.nama}
                      onChange={(e) =>
                        setFormData({ ...formData, nama: e.target.value })
                      }
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Email</label>
                    <input
                      type="email"
                      value={formData.email}
                      onChange={(e) =>
                        setFormData({ ...formData, email: e.target.value })
                      }
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Program Studi</label>
                    <select
                      value={formData.id_program_studi}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          id_program_studi: e.target.value,
                        })
                      }
                      required
                    >
                      <option value="">Pilih Program Studi</option>
                      {programStudi.map((ps) => (
                        <option key={ps.id} value={ps.id}>
                          {ps.nama} ({ps.jenjang})
                        </option>
                      ))}
                    </select>
                  </div>
                  {!editingId && (
                    <div className="form-group">
                      <label>Password</label>
                      <input
                        type="password"
                        value={formData.password}
                        onChange={(e) =>
                          setFormData({ ...formData, password: e.target.value })
                        }
                        required={!editingId}
                      />
                    </div>
                  )}
                </div>
                <div style={{ display: "flex", gap: "10px" }}>
                  <button type="submit" className="btn btn--primary">
                    Simpan
                  </button>
                  <button
                    type="button"
                    className="btn btn--ghost"
                    onClick={handleCloseForm}
                  >
                    Batal
                  </button>
                </div>
              </form>
            </div>
          )}

          {loading ? (
            <p>Memuat data...</p>
          ) : (
            <div className="booking-table-container">
              <table className="booking-table">
                <thead>
                  <tr>
                    <th>NIP</th>
                    <th>Nama</th>
                    <th>Email</th>
                    <th>Program Studi</th>
                    <th>Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredDosenWali.length === 0 && (
                    <tr>
                      <td colSpan="5" className="text-center">
                        Tidak ada data dosen wali.
                      </td>
                    </tr>
                  )}
                  {filteredDosenWali.map((d) => (
                    <tr key={d.id_dosen_wali}>
                      <td>{d.nip}</td>
                      <td>{d.nama}</td>
                      <td>{d.email}</td>
                      <td>{d.program_studi}</td>
                      <td>
                        <div style={{ display: "flex", gap: "8px" }}>
                          <button
                            className="btn btn--primary btn--sm"
                            onClick={() => handleOpenForm(d)}
                          >
                            <FaEdit />
                          </button>
                          <button
                            className="btn btn--danger btn--sm"
                            onClick={() => handleDelete(d.id_dosen_wali)}
                          >
                            <FaTrash />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
