import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { FaBars, FaPlus, FaEdit, FaTrash, FaSearch } from "react-icons/fa";
import { useAuth } from "../hooks/useAuth";
import Sidebar from "../components/Sidebar";
import { api } from "../api/client";

export default function AdminMahasiswaPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 768);
  const [mahasiswa, setMahasiswa] = useState([]);
  const [programStudi, setProgramStudi] = useState([]);
  const [dosenWali, setDosenWali] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [formData, setFormData] = useState({
    nim: "",
    nama: "",
    email: "",
    semester: 1,
    id_program_studi: "",
    id_dosen_wali: "",
    tahun_akademik: "",
    password: "",
  });

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [mhsRes, psRes, dosenRes] = await Promise.all([
        fetch(`${api.BASE_URL}/admin/mahasiswa`),
        fetch(`${api.BASE_URL}/admin/program-studi`),
        fetch(`${api.BASE_URL}/admin/dosen-wali`),
      ]);
      const mhsData = await mhsRes.json();
      const psData = await psRes.json();
      const dosenData = await dosenRes.json();
      setMahasiswa(mhsData);
      setProgramStudi(psData);
      setDosenWali(dosenData);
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
      setEditingId(item.id_mahasiswa);
      setFormData({
        nim: item.nim,
        nama: item.nama,
        email: item.email,
        semester: item.semester,
        id_program_studi: item.id_program_studi,
        id_dosen_wali: "",
        tahun_akademik: "",
        password: "",
      });
    } else {
      setEditingId(null);
      setFormData({
        nim: "",
        nama: "",
        email: "",
        semester: 1,
        id_program_studi: "",
        id_dosen_wali: "",
        tahun_akademik: "",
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
        ? `${api.BASE_URL}/admin/mahasiswa/${editingId}`
        : `${api.BASE_URL}/admin/mahasiswa`;
      const method = editingId ? "PUT" : "POST";
      const payload = editingId
        ? {
            nim: formData.nim,
            nama: formData.nama,
            email: formData.email,
            semester: formData.semester,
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
          ? "Mahasiswa berhasil diupdate."
          : "Mahasiswa berhasil ditambahkan.",
      );
      handleCloseForm();
      fetchData();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Yakin ingin menghapus mahasiswa ini?")) return;
    try {
      const res = await fetch(`${api.BASE_URL}/admin/mahasiswa/${id}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error("Gagal menghapus mahasiswa.");
      alert("Mahasiswa berhasil dihapus.");
      fetchData();
    } catch (err) {
      alert(err.message);
    }
  };

  const filteredMahasiswa = mahasiswa.filter(
    (m) =>
      m.nama.toLowerCase().includes(searchTerm.toLowerCase()) ||
      m.nim.toLowerCase().includes(searchTerm.toLowerCase()) ||
      m.email.toLowerCase().includes(searchTerm.toLowerCase()),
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
            <span className="chat-header-role">Admin - Mahasiswa</span>
          </div>
          <button className="btn btn--ghost btn--sm" onClick={logout}>
            Keluar
          </button>
        </header>

        <div className="dashboard-content">
          <div className="dashboard-header-text">
            <h2>Kelola Mahasiswa</h2>
            <p>Daftar lengkap mahasiswa dengan fitur CRUD.</p>
          </div>

          <div style={{ display: "flex", gap: "12px", marginBottom: "20px" }}>
            <div style={{ flex: 1, position: "relative" }}>
              <input
                type="text"
                placeholder="Cari mahasiswa (nama, NIM, email)..."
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
              <FaPlus /> Tambah Mahasiswa
            </button>
          </div>

          {showForm && (
            <div className="dashboard-card" style={{ marginBottom: "20px" }}>
              <h3>{editingId ? "Edit Mahasiswa" : "Tambah Mahasiswa"}</h3>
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
                    <label>NIM</label>
                    <input
                      type="text"
                      value={formData.nim}
                      onChange={(e) =>
                        setFormData({ ...formData, nim: e.target.value })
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
                    <label>Semester</label>
                    <input
                      type="number"
                      min="1"
                      max="14"
                      value={formData.semester}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          semester: parseInt(e.target.value),
                        })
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
                      <label>Dosen Wali</label>
                      <select
                        value={formData.id_dosen_wali}
                        onChange={(e) =>
                          setFormData({
                            ...formData,
                            id_dosen_wali: e.target.value,
                          })
                        }
                        required
                      >
                        <option value="">Pilih Dosen Wali</option>
                        {dosenWali.map((dw) => (
                          <option key={dw.id_dosen_wali} value={dw.id_dosen_wali}>
                            {dw.nama} ({dw.nip})
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  {!editingId && (
                    <div className="form-group">
                      <label>Tahun Akademik</label>
                      <input
                        type="text"
                        value={formData.tahun_akademik}
                        onChange={(e) =>
                          setFormData({
                            ...formData,
                            tahun_akademik: e.target.value,
                          })
                        }
                        placeholder="2025/2026"
                        required
                      />
                    </div>
                  )}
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
                    <th>NIM</th>
                    <th>Nama</th>
                    <th>Email</th>
                    <th>Semester</th>
                    <th>Program Studi</th>
                    <th>Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredMahasiswa.length === 0 && (
                    <tr>
                      <td colSpan="6" className="text-center">
                        Tidak ada data mahasiswa.
                      </td>
                    </tr>
                  )}
                  {filteredMahasiswa.map((m) => (
                    <tr key={m.id_mahasiswa}>
                      <td>{m.nim}</td>
                      <td>{m.nama}</td>
                      <td>{m.email}</td>
                      <td>{m.semester}</td>
                      <td>{m.program_studi}</td>
                      <td>
                        <div style={{ display: "flex", gap: "8px" }}>
                          <button
                            className="btn btn--primary btn--sm"
                            onClick={() => handleOpenForm(m)}
                          >
                            <FaEdit />
                          </button>
                          <button
                            className="btn btn--danger btn--sm"
                            onClick={() => handleDelete(m.id_mahasiswa)}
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
