import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { FaBars, FaUserGraduate, FaChalkboardTeacher } from 'react-icons/fa'
import { useAuth } from '../hooks/useAuth'
import Sidebar from '../components/Sidebar'
import { api } from '../api/client'

export default function AdminDashboardPage() {
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 768)
  const [mahasiswa, setMahasiswa] = useState([])
  const [dosenWali, setDosenWali] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!user || user.role !== 'admin') {
      navigate('/login')
      return
    }

    async function fetchData() {
      setLoading(true)
      try {
        const [mhsRes, dosenRes] = await Promise.all([
          fetch(`${api.BASE_URL}/admin/mahasiswa`),
          fetch(`${api.BASE_URL}/admin/dosen-wali`)
        ])
        const mhsData = await mhsRes.json()
        const dosenData = await dosenRes.json()
        setMahasiswa(mhsData.slice(0, 10))
        setDosenWali(dosenData.slice(0, 10))
      } catch (err) {
        console.error('Gagal load data', err)
      } finally {
        setLoading(false)
      }
    }

    fetchData()
  }, [user, navigate])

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
          <button className="btn-icon" onClick={() => setSidebarOpen(prev => !prev)}>
            <FaBars aria-hidden="true" />
          </button>
          <div className="chat-header-title">
            <span className="chat-header-name">{user?.nama || 'Admin'}</span>
            <span className="chat-header-role">Admin</span>
          </div>
          <button className="btn btn--ghost btn--sm" onClick={logout}>Keluar</button>
        </header>

        <div className="dashboard-content">
          <div className="dashboard-header-text">
            <h2>Dashboard Admin</h2>
            <p>Ringkasan data dosen wali dan mahasiswa.</p>
          </div>

          {loading ? (
            <p>Memuat data...</p>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '20px' }}>
              {/* Tabel Dosen Wali */}
              <div className="dashboard-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
                  <h3><FaChalkboardTeacher /> Dosen Wali</h3>
                  <button className="btn btn--primary btn--sm" onClick={() => navigate('/admin/dosen-wali')}>
                    Lihat Semua
                  </button>
                </div>
                <div className="booking-table-container">
                  <table className="booking-table">
                    <thead>
                      <tr>
                        <th>NIP</th>
                        <th>Nama</th>
                        <th>Email</th>
                        <th>Program Studi</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dosenWali.length === 0 && (
                        <tr><td colSpan="4" className="text-center">Belum ada data dosen wali.</td></tr>
                      )}
                      {dosenWali.map(d => (
                        <tr key={d.id_dosen_wali}>
                          <td>{d.nip}</td>
                          <td>{d.nama}</td>
                          <td>{d.email}</td>
                          <td>{d.program_studi}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Tabel Mahasiswa */}
              <div className="dashboard-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
                  <h3><FaUserGraduate /> Mahasiswa</h3>
                  <button className="btn btn--primary btn--sm" onClick={() => navigate('/admin/mahasiswa')}>
                    Lihat Semua
                  </button>
                </div>
                <div className="booking-table-container">
                  <table className="booking-table">
                    <thead>
                      <tr>
                        <th>NIM</th>
                        <th>Nama</th>
                        <th>Email</th>
                        <th>Semester</th>
                      </tr>
                    </thead>
                    <tbody>
                      {mahasiswa.length === 0 && (
                        <tr><td colSpan="4" className="text-center">Belum ada data mahasiswa.</td></tr>
                      )}
                      {mahasiswa.map(m => (
                        <tr key={m.id_mahasiswa}>
                          <td>{m.nim}</td>
                          <td>{m.nama}</td>
                          <td>{m.email}</td>
                          <td>{m.semester}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
