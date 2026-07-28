import { useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import {
  FaCalendarAlt,
  FaChalkboardTeacher,
  FaEllipsisV,
  FaHome,
  FaPen,
  FaPlus,
  FaRegCommentDots,
  FaTrash,
  FaTimes,
  FaUserGraduate,
  FaUserShield,
} from "react-icons/fa";

export default function Sidebar({
  sessions = [],
  currentSessionId,
  onNewChat,
  onSelectSession,
  onRenameSession,
  onDeleteSession,
  isOpen,
  onClose,
  hideNewChat = false,
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const [openMenuId, setOpenMenuId] = useState(null);

  const handleRename = async (session) => {
    setOpenMenuId(null);
    const nextTitle = window.prompt("Ganti nama chat", session.title);
    if (!nextTitle || nextTitle.trim() === session.title) return;
    await onRenameSession?.(session.id, nextTitle.trim());
  };

  const handleDelete = async (session) => {
    setOpenMenuId(null);
    const confirmed = window.confirm(`Hapus chat "${session.title}"?`);
    if (!confirmed) return;
    await onDeleteSession?.(session.id);
  };

  const isAdminRoute = location.pathname.startsWith("/admin");

  return (
    <>
      {isOpen && <div className="sidebar-overlay" onClick={onClose} />}

      <aside
        className={`sidebar ${isOpen ? "sidebar--open" : "sidebar--closed"}`}
      >
        <div className="sidebar-header">
          <div className="sidebar-logo">
            <span>Awali</span>
          </div>
          <button
            className="btn-icon sidebar-close"
            onClick={onClose}
            title="Tutup sidebar"
          >
            <FaTimes aria-hidden="true" />
          </button>
        </div>

        <div className="sidebar-nav">
          {!isAdminRoute && (
            <>
              <button
                className={`nav-item ${location.pathname === "/dashboard" ? "nav-item--active" : ""}`}
                onClick={() => {
                  navigate("/dashboard");
                  onClose?.();
                }}
              >
                <FaHome className="nav-icon" aria-hidden="true" />
                <span>Dasbor</span>
              </button>
              <button
                className={`nav-item ${location.pathname === "/booking" ? "nav-item--active" : ""}`}
                onClick={() => {
                  navigate("/booking");
                  onClose?.();
                }}
              >
                <FaCalendarAlt className="nav-icon" aria-hidden="true" />
                <span>Booking</span>
              </button>
            </>
          )}

          {isAdminRoute && (
            <>
              <button
                className={`nav-item ${location.pathname === "/admin" ? "nav-item--active" : ""}`}
                onClick={() => {
                  navigate("/admin");
                  onClose?.();
                }}
              >
                <FaUserShield className="nav-icon" aria-hidden="true" />
                <span>Dashboard Admin</span>
              </button>
              <button
                className={`nav-item ${location.pathname === "/admin/dosen-wali" ? "nav-item--active" : ""}`}
                onClick={() => {
                  navigate("/admin/dosen-wali");
                  onClose?.();
                }}
              >
                <FaChalkboardTeacher className="nav-icon" aria-hidden="true" />
                <span>Dosen Wali</span>
              </button>
              <button
                className={`nav-item ${location.pathname === "/admin/mahasiswa" ? "nav-item--active" : ""}`}
                onClick={() => {
                  navigate("/admin/mahasiswa");
                  onClose?.();
                }}
              >
                <FaUserGraduate className="nav-icon" aria-hidden="true" />
                <span>Mahasiswa</span>
              </button>
            </>
          )}
        </div>

        {!hideNewChat && !isAdminRoute && (
          <>
            <hr className="sidebar-divider" />

            <div className="sidebar-chat-actions">
              <button className="btn-new-chat" onClick={onNewChat}>
                <FaPlus aria-hidden="true" />
                <span>Chat Baru</span>
              </button>
            </div>

            <div className="sidebar-sessions">
              <h3 className="sidebar-subtitle">Recent Chat</h3>
              {sessions.length === 0 && (
                <p className="sidebar-empty">Belum ada riwayat percakapan.</p>
              )}
              {sessions.map((session) => (
                <div
                  key={session.id}
                  className={`session-row ${session.id === currentSessionId ? "session-row--active" : ""}`}
                >
                  <button
                    className="session-item"
                    onClick={() => onSelectSession(session.id)}
                    title={session.title}
                  >
                    <FaRegCommentDots
                      className="session-icon"
                      aria-hidden="true"
                    />
                    <span className="session-title">{session.title}</span>
                  </button>
                  <button
                    className="session-menu-btn"
                    onClick={(event) => {
                      event.stopPropagation();
                      setOpenMenuId(
                        openMenuId === session.id ? null : session.id,
                      );
                    }}
                    title="Menu chat"
                  >
                    <FaEllipsisV aria-hidden="true" />
                  </button>
                  {openMenuId === session.id && (
                    <div className="session-menu">
                      <button onClick={() => handleRename(session)}>
                        <FaPen aria-hidden="true" />
                        <span>Rename</span>
                      </button>
                      <button
                        className="session-menu-danger"
                        onClick={() => handleDelete(session)}
                      >
                        <FaTrash aria-hidden="true" />
                        <span>Hapus</span>
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </>
        )}
      </aside>
    </>
  );
}
