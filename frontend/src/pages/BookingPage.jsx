import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { FaBars, FaPlus } from "react-icons/fa";
import { useAuth } from "../hooks/useAuth";
import { useSessions } from "../hooks/useSessions";
import Sidebar from "../components/Sidebar";
import { api } from "../api/client";

export default function BookingPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { sessions, openSession, renameSession, deleteSession } =
    useSessions(user);
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 768);
  const [bookings, setBookings] = useState([]);
  const [jadwal, setJadwal] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submittingBooking, setSubmittingBooking] = useState(false);
  const [bookingForm, setBookingForm] = useState({
    tanggal_usulan: "",
    jam_mulai: "",
    keterangan: "",
    id_jadwal: "",
  });

  const fetchBookings = useCallback(async () => {
    if (!user?.id_user) return;

    try {
      const res = await fetch(
        `${api.BASE_URL}/booking?user_id=${user.id_user}`,
      );
      const data = await res.json();
      setBookings(data);
    } catch (err) {
      console.error("Gagal load booking", err);
    }
  }, [user]);

  const fetchJadwal = useCallback(async () => {
    if (!user?.id_user) return;

    try {
      const res = await fetch(
        `${api.BASE_URL}/dashboard/jadwal?user_id=${user.id_user}`,
      );
      const data = await res.json();
      setJadwal(data);
    } catch (err) {
      console.error("Gagal load jadwal", err);
    }
  }, [user]);

  useEffect(() => {
    if (!user) {
      navigate("/login");
      return;
    }

    async function fetchInitialData() {
      setLoading(true);
      await Promise.all([fetchBookings(), fetchJadwal()]);
      setLoading(false);
    }

    fetchInitialData();
  }, [user, navigate, fetchBookings, fetchJadwal]);

  const handleBookingFormChange = (field, value) => {
    setBookingForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleSelectJadwal = (idJadwal) => {
    const selected = jadwal.find((j) => String(j.id) === String(idJadwal));
    setBookingForm((prev) => ({
      ...prev,
      id_jadwal: idJadwal,
      tanggal_usulan: selected?.tanggal || prev.tanggal_usulan,
      jam_mulai: selected?.jam_mulai || prev.jam_mulai,
    }));
  };

  const handleCreateBooking = async (event) => {
    event.preventDefault();
    const tanggal = bookingForm.tanggal_usulan.trim();
    const jam = bookingForm.jam_mulai.trim();
    const keterangan = bookingForm.keterangan.trim();

    if (!tanggal || !jam || !keterangan) {
      alert("Tanggal, jam, dan keterangan wajib diisi.");
      return;
    }

    try {
      setSubmittingBooking(true);
      const res = await fetch(`${api.BASE_URL}/booking`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: user.id_user,
          tanggal_usulan: tanggal,
          jam_mulai: jam,
          keterangan,
          id_jadwal: bookingForm.id_jadwal
            ? Number(bookingForm.id_jadwal)
            : null,
        }),
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Gagal mengajukan booking");
      }
      setBookingForm({
        tanggal_usulan: "",
        jam_mulai: "",
        keterangan: "",
        id_jadwal: "",
      });
      await fetchBookings();
    } catch (err) {
      alert(err.message);
    } finally {
      setSubmittingBooking(false);
    }
  };

  const handleUpdateStatus = async (
    id_booking,
    status,
    catatan_dosen = null,
  ) => {
    try {
      const res = await fetch(`${api.BASE_URL}/booking/${id_booking}/status`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: user.id_user, status, catatan_dosen }),
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Gagal update status");
      }
      fetchBookings(); // Refresh list
    } catch (err) {
      alert(err.message);
    }
  };

  const handleRejectBooking = (id_booking) => {
    const reason = window.prompt("Masukkan alasan penolakan booking");
    if (reason === null) return;

    const catatan = reason.trim();
    if (!catatan) {
      alert("Alasan penolakan wajib diisi.");
      return;
    }

    handleUpdateStatus(id_booking, "ditolak", catatan);
  };

  const roleBadge = user?.role === "dosen_wali" ? "Dosen Wali" : "Mahasiswa";
  const displayName =
    user?.display_name ||
    user?.nama_mahasiswa ||
    user?.nama_dosen_wali ||
    user?.nama;
  const availableJadwal = jadwal.filter((j) => j.status === "tersedia");
  const badgeClass = (status) => {
    if (status === "menunggu") return "yellow";
    if (status === "disetujui") return "green";
    if (status === "terlambat") return "gray";
    return "red";
  };

  return (
    <div className="chat-layout">
      <Sidebar
        sessions={sessions}
        currentSessionId={null}
        onNewChat={() => navigate("/chat", { state: { newChat: true } })}
        onSelectSession={(id) => {
          openSession(id);
          setSidebarOpen(false);
        }}
        onRenameSession={renameSession}
        onDeleteSession={deleteSession}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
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
            <span className="chat-header-name">{displayName}</span>
            <span className="chat-header-role">{roleBadge}</span>
          </div>
          <button className="btn btn--ghost btn--sm" onClick={logout}>
            Keluar
          </button>
        </header>

        <div className="dashboard-content">
          <div className="dashboard-header-text">
            <h2>Manajemen Booking Perwalian</h2>
            <p>
              {user?.role === "dosen_wali"
                ? "Daftar request perwalian dari mahasiswa bimbingan Anda."
                : "Riwayat pengajuan booking perwalian Anda."}
            </p>
          </div>

          {user?.role === "mahasiswa" && (
            <form
              className="booking-form dashboard-card"
              onSubmit={handleCreateBooking}
            >
              <h3>
                <FaPlus aria-hidden="true" /> Ajukan Booking
              </h3>

              <div className="booking-form-grid">
                <div className="form-group">
                  <label htmlFor="booking-date">Tanggal usulan</label>
                  <input
                    id="booking-date"
                    type="date"
                    value={bookingForm.tanggal_usulan}
                    onChange={(e) =>
                      handleBookingFormChange("tanggal_usulan", e.target.value)
                    }
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="booking-time">Jam mulai</label>
                  <input
                    id="booking-time"
                    type="time"
                    value={bookingForm.jam_mulai}
                    onChange={(e) =>
                      handleBookingFormChange("jam_mulai", e.target.value)
                    }
                  />
                </div>
              </div>

              <div className="form-group">
                <label htmlFor="booking-slot">Slot dosen wali (opsional)</label>
                <select
                  id="booking-slot"
                  value={bookingForm.id_jadwal}
                  onChange={(e) => handleSelectJadwal(e.target.value)}
                >
                  <option value="">Booking bebas tanpa slot</option>
                  {availableJadwal.map((j) => (
                    <option key={j.id} value={j.id}>
                      ID {j.id} - {j.tanggal} {j.jam_mulai}-{j.jam_selesai}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label htmlFor="booking-note">Keterangan</label>
                <textarea
                  id="booking-note"
                  rows="3"
                  value={bookingForm.keterangan}
                  onChange={(e) =>
                    handleBookingFormChange("keterangan", e.target.value)
                  }
                  placeholder="Contoh: Konsultasi KRS semester depan"
                />
              </div>

              <button
                className="btn btn--primary"
                type="submit"
                disabled={submittingBooking}
              >
                {submittingBooking ? "Mengajukan..." : "Ajukan Booking"}
              </button>
            </form>
          )}

          {loading ? (
            <p>Memuat data...</p>
          ) : (
            <div className="booking-list">
              {bookings.length === 0 && (
                <p className="empty-text text-center">
                  Belum ada data booking.
                </p>
              )}
              {bookings.map((b) => {
                const statusLabel = b.display_status || b.status;

                return (
                  <div className="booking-card" key={b.id}>
                    <div className="booking-card-header">
                      <div>
                        <div className="booking-date">{b.tanggal}</div>
                        <div className="text-muted text-sm">{b.jam_mulai}</div>
                      </div>
                      <span
                        className={`badge badge--${badgeClass(statusLabel)}`}
                      >
                        {statusLabel}
                      </span>
                    </div>

                    <div className="booking-card-body">
                      {user?.role === "dosen_wali" && (
                        <div className="booking-field">
                          <span className="booking-label">Mahasiswa</span>
                          <span className="booking-value">
                            {b.nama_mahasiswa}
                          </span>
                          <span className="text-muted text-sm">{b.nim}</span>
                        </div>
                      )}
                      {user?.role === "mahasiswa" && (
                        <div className="booking-field">
                          <span className="booking-label">Dosen Wali</span>
                          <span className="booking-value">{b.nama_dosen}</span>
                        </div>
                      )}
                      <div className="booking-field">
                        <span className="booking-label">Keterangan</span>
                        <span className="booking-value">
                          {b.keterangan || "-"}
                        </span>
                      </div>
                      {b.id_jadwal && (
                        <div className="booking-field">
                          <span className="booking-label">Slot dosen wali</span>
                          <span className="booking-value">
                            ID Jadwal {b.id_jadwal}
                          </span>
                        </div>
                      )}
                      {b.catatan_dosen && (
                        <div className="booking-field">
                          <span className="booking-label">Catatan dosen</span>
                          <span className="booking-value">
                            {b.catatan_dosen}
                          </span>
                        </div>
                      )}
                    </div>

                    {user?.role === "dosen_wali" && (
                      <div className="booking-card-actions">
                        {statusLabel === "menunggu" ? (
                          <>
                            <button
                              className="btn btn--primary btn--sm"
                              onClick={() =>
                                handleUpdateStatus(b.id, "disetujui")
                              }
                            >
                              Setujui
                            </button>
                            <button
                              className="btn btn--danger btn--sm"
                              onClick={() => handleRejectBooking(b.id)}
                            >
                              Tolak
                            </button>
                          </>
                        ) : (
                          <span className="text-muted text-sm">
                            {statusLabel === "terlambat"
                              ? "Tidak dapat diproses"
                              : "Selesai"}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
