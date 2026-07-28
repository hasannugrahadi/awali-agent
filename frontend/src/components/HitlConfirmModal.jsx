const TOOL_LABELS = {
  buat_pengumuman: {
    title: 'Konfirmasi Pengumuman',
    description: 'Agen ingin mengirim pengumuman berikut ke mahasiswa bimbingan Anda.',
    approve: 'Izinkan & Kirim',
  },
  buat_jadwal_perwalian: {
    title: 'Konfirmasi Jadwal',
    description: 'Agen ingin membuat slot jadwal perwalian berikut.',
    approve: 'Izinkan & Buat',
  },
  booking_perwalian: {
    title: 'Konfirmasi Booking',
    description: 'Agen ingin mengajukan booking perwalian berikut.',
    approve: 'Izinkan & Ajukan',
  },
  kelola_booking_mahasiswa: {
    title: 'Konfirmasi Booking',
    description: 'Agen ingin mengubah status booking mahasiswa berikut.',
    approve: 'Izinkan & Simpan',
  },
}

const FIELD_LABELS = {
  judul: 'Judul',
  isi: 'Isi',
  tanggal_pengumuman: 'Tanggal pengumuman',
  tanggal_usulan: 'Tanggal usulan',
  tanggal_mulai: 'Tanggal mulai',
  jumlah_hari: 'Jumlah hari',
  jam_mulai: 'Jam mulai',
  jam_selesai: 'Jam selesai',
  keterangan: 'Keterangan',
  catatan_dosen: 'Catatan dosen',
  id_booking: 'ID booking',
  id_jadwal: 'ID jadwal',
  aksi: 'Aksi',
}

function formatValue(value) {
  if (value === null || value === undefined || value === '') return '-'
  if (typeof value === 'object') return JSON.stringify(value, null, 2)
  return String(value)
}

function getActionRequests(hitl) {
  if (Array.isArray(hitl?.action_requests) && hitl.action_requests.length > 0) {
    return hitl.action_requests
  }
  if (hitl?.tool_name) {
    return [{ name: hitl.tool_name, args: hitl.args || {} }]
  }
  return []
}

export default function HitlConfirmModal({ hitl, onApprove, onReject }) {
  if (!hitl) return null

  const actionRequests = getActionRequests(hitl)
  const firstTool = actionRequests[0]?.name
  const copy = TOOL_LABELS[firstTool] || {
    title: 'Konfirmasi Aksi',
    description: 'Agen ingin menjalankan aksi berikut.',
    approve: 'Izinkan',
  }

  return (
    <div className="hitl-overlay">
      <div className="hitl-modal">
        <div className="hitl-header">
          <span className="hitl-icon">!</span>
          <h2>{copy.title}</h2>
        </div>

        <p className="hitl-desc">{copy.description}</p>

        <div className="hitl-preview">
          {actionRequests.map((request, index) => {
            const args = request.args || {}
            const entries = Object.entries(args)

            return (
              <div className="hitl-action" key={`${request.name}-${index}`}>
                {actionRequests.length > 1 && (
                  <div className="hitl-tool-name">{request.name}</div>
                )}
                {entries.length === 0 ? (
                  <div className="hitl-preview-row">
                    <span className="hitl-label">Argumen</span>
                    <span className="hitl-value">-</span>
                  </div>
                ) : (
                  entries.map(([key, value]) => (
                    <div className="hitl-preview-row" key={key}>
                      <span className="hitl-label">{FIELD_LABELS[key] || key}</span>
                      <span className="hitl-value hitl-value--body">
                        {formatValue(value)}
                      </span>
                    </div>
                  ))
                )}
              </div>
            )
          })}
        </div>

        <div className="hitl-actions">
          <button className="btn btn--danger" onClick={onReject}>
            Batalkan
          </button>
          <button className="btn btn--primary" onClick={onApprove}>
            {copy.approve}
          </button>
        </div>
      </div>
    </div>
  )
}
