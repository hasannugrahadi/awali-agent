import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { FaBars, FaBell, FaCalendarAlt, FaEdit, FaTimes, FaUserGraduate } from 'react-icons/fa'
import { useAuth } from '../hooks/useAuth'
import { useSessions } from '../hooks/useSessions'
import Sidebar from '../components/Sidebar'
import { api } from '../api/client'

export default function DashboardPage() {
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const { sessions, openSession, renameSession, deleteSession } = useSessions(user)
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 768)
  const [pengumuman, setPengumuman] = useState([])
  const [jadwal, setJadwal] = useState([])
  const [loading, setLoading] = useState(true)
  const [editingPengumuman, setEditingPengumuman] = useState(null)
  const [savingPengumuman, setSavingPengumuman] = useState(false)
  const [pengumumanError, setPengumumanError] = useState('')
  const [editForm, setEditForm] = useState({
    judul: '',
    isi_pengumuman: '',
    published_at: '',
  })

  const isDosenWali = user?.role === 'dosen_wali'

  const normalizeDatetimeLocal = (value) => {
    if (!value) return ''
    return String(value).slice(0, 16)
  }

  useEffect(() => {
    if (!user) {
      navigate('/login')
      return
    }

    async function fetchData() {
      try {
        const [resPengumuman, resJadwal] = await Promise.all([
          fetch(`${api.BASE_URL}/dashboard/pengumuman?user_id=${user.id_user}`).then(r => r.json()),
          fetch(`${api.BASE_URL}/dashboard/jadwal?user_id=${user.id_user}`).then(r => r.json())
        ])

        const pengumumanUnik = []
        const pengumumanDilihat = new Set()

        for (const p of resPengumuman) {
          const kunciUnik = `${p.judul.trim()}-${p.isi.trim()}-${p.published_at || p.tanggal}`
          
          if (!pengumumanDilihat.has(kunciUnik)) {
            pengumumanDilihat.add(kunciUnik)
            pengumumanUnik.push(p)
          }
        }
        setPengumuman(pengumumanUnik) 
        setJadwal(resJadwal)
      } catch (err) {
        console.error("Gagal load dashboard", err)
      } finally {
        setLoading(false)
      }
    }
    
    fetchData()
  }, [user, navigate])

  const roleBadge = user?.role === 'dosen_wali' ? 'Dosen Wali' : 'Mahasiswa'
  const displayName = user?.display_name || user?.nama_mahasiswa || user?.nama_dosen_wali || user?.nama

  const openEditPengumuman = (item) => {
    setPengumumanError('')
    setEditingPengumuman(item)
    setEditForm({
      judul: item.judul || '',
      isi_pengumuman: item.isi || '',
      published_at: normalizeDatetimeLocal(item.published_at),
    })
  }

  const closeEditPengumuman = () => {
    if (savingPengumuman) return
    setEditingPengumuman(null)
    setPengumumanError('')
  }

  const handleUpdatePengumuman = async (event) => {
    event.preventDefault()

    if (!editingPengumuman) return

    const judul = editForm.judul.trim()
    const isi_pengumuman = editForm.isi_pengumuman.trim()

    if (!judul || !isi_pengumuman) {
      setPengumumanError('Judul dan isi pengumuman wajib diisi.')
      return
    }

    try {
      setSavingPengumuman(true)
      await api.updatePengumuman(editingPengumuman.id, {
        user_id: user.id_user,
        judul,
        isi_pengumuman,
        published_at: editForm.published_at || null,
      })

      setPengumuman((prev) =>
        prev.map((item) =>
          item.id === editingPengumuman.id
            ? {
                ...item,
                judul,
                isi: isi_pengumuman,
                published_at: editForm.published_at || item.published_at,
                tanggal: editForm.published_at
                  ? `${editForm.published_at.slice(0, 10)} ${editForm.published_at.slice(11, 16)}`
                  : item.tanggal,
              }
            : item,
        ),
      )
      setEditingPengumuman(null)
    } catch (err) {
      setPengumumanError(err.message)
    } finally {
      setSavingPengumuman(false)
    }
  }

  return (
    <div className="chat-layout">
      <Sidebar
        sessions={sessions}
        currentSessionId={null}
        onNewChat={() => navigate('/chat', { state: { newChat: true } })}
        onSelectSession={(id) => {
          openSession(id)
          setSidebarOpen(false)
        }}
        onRenameSession={renameSession}
        onDeleteSession={deleteSession}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="chat-main bg-surface">
        <header className="chat-header">
          <button className="btn-icon" onClick={() => setSidebarOpen(prev => !prev)}>
            <FaBars aria-hidden="true" />
          </button>
          <div className="chat-header-title">
            <span className="chat-header-name">{displayName}</span>
            <span className="chat-header-role">{roleBadge}</span>
          </div>
          <button className="btn btn--ghost btn--sm" onClick={logout}>Keluar</button>
        </header>

        <div className="dashboard-content">
          <div className="dashboard-header-text">
            <h2>Ringkasan Dasbor</h2>
            <p>Selamat datang di panel perwalian akademik Anda.</p>
          </div>

          {loading ? (
            <p>Memuat data...</p>
          ) : (
            <div className="dashboard-stack">
              {/* Kolom Pengumuman */}
              <div className="dashboard-card">
                <h3><FaBell aria-hidden="true" /> Pengumuman Terbaru</h3>
                <div className="card-list">
                  {pengumuman.length === 0 ? (
                    <p className="empty-text">Belum ada pengumuman.</p>
                  ) : (
                    pengumuman.map(p => (
                      <div key={p.id} className="list-item">
                        <div className="list-item-header">
                          <div className="list-item-heading">
                            <span className="item-title">{p.judul}</span>
                            <span className="item-date">{p.tanggal}</span>
                          </div>
                          {isDosenWali && (
                            <button
                              type="button"
                              className="btn btn--ghost btn--sm pengumuman-edit-btn"
                              onClick={() => openEditPengumuman(p)}
                            >
                              <FaEdit aria-hidden="true" /> Edit
                            </button>
                          )}
                        </div>
                        <p className="item-desc">{p.isi}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Kolom Jadwal */}
              <div className="dashboard-card">
                <h3><FaCalendarAlt aria-hidden="true" /> Jadwal Perwalian Mendatang</h3>
                <div className="card-list">
                  {jadwal.length === 0 ? (
                    <p className="empty-text">Belum ada jadwal yang tersedia.</p>
                  ) : (
                    jadwal.map(j => (
                      <div key={j.id} className="list-item">
                        <div className="list-item-header">
                          <span className="item-title">{j.tanggal}</span>
                          <span className="badge badge--blue">{j.status}</span>
                        </div>
                        <p className="item-desc">
                          Pukul {j.jam_mulai} - {j.jam_selesai}
                        </p>
                        {isDosenWali && j.pendaftar && j.pendaftar.length > 0 && (
                          <div className="mt-10" style={{ marginTop: '12px' }}>
                            <span className="item-desc" style={{ fontWeight: '600' }}>Pendaftar:</span>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '8px' }}>
                              {j.pendaftar.map((p, idx) => (
                                <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', backgroundColor: 'var(--surface-color)', padding: '8px 12px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
                                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                    <FaUserGraduate style={{ color: 'var(--primary-color)', fontSize: '0.9rem' }} />
                                    <div style={{ display: 'flex', flexDirection: 'column' }}>
                                      <span className="text-sm" style={{ fontWeight: '500' }}>{p.nama}</span>
                                      <span className="text-muted" style={{ fontSize: '0.75rem' }}>{p.nim}</span>
                                    </div>
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {editingPengumuman && (
        <div className="hitl-overlay" role="dialog" aria-modal="true" aria-labelledby="edit-pengumuman-title">
          <div className="hitl-modal pengumuman-modal">
            <div className="hitl-header">
              <span className="hitl-icon"><FaEdit aria-hidden="true" /></span>
              <h2 id="edit-pengumuman-title">Edit Pengumuman</h2>
              <button
                type="button"
                className="btn-icon pengumuman-close-btn"
                onClick={closeEditPengumuman}
                aria-label="Tutup"
                disabled={savingPengumuman}
              >
                <FaTimes aria-hidden="true" />
              </button>
            </div>

            <form className="pengumuman-form" onSubmit={handleUpdatePengumuman}>
              <div className="form-group">
                <label htmlFor="pengumuman-judul">Judul</label>
                <input
                  id="pengumuman-judul"
                  type="text"
                  value={editForm.judul}
                  onChange={(event) => setEditForm((prev) => ({ ...prev, judul: event.target.value }))}
                  disabled={savingPengumuman}
                />
              </div>

              <div className="form-group">
                <label htmlFor="pengumuman-isi">Isi Pengumuman</label>
                <textarea
                  id="pengumuman-isi"
                  value={editForm.isi_pengumuman}
                  onChange={(event) => setEditForm((prev) => ({ ...prev, isi_pengumuman: event.target.value }))}
                  disabled={savingPengumuman}
                />
              </div>

              <div className="form-group">
                <label htmlFor="pengumuman-tanggal">Tanggal tampil</label>
                <input
                  id="pengumuman-tanggal"
                  type="datetime-local"
                  value={editForm.published_at}
                  onChange={(event) => setEditForm((prev) => ({ ...prev, published_at: event.target.value }))}
                  disabled={savingPengumuman}
                />
              </div>

              {pengumumanError && <div className="login-error">{pengumumanError}</div>}

              <div className="hitl-actions">
                <button
                  type="button"
                  className="btn btn--ghost"
                  onClick={closeEditPengumuman}
                  disabled={savingPengumuman}
                >
                  Batal
                </button>
                <button type="submit" className="btn btn--primary" disabled={savingPengumuman}>
                  {savingPengumuman ? 'Menyimpan...' : 'Simpan Perubahan'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
