import { useRef } from 'react'
import { api } from '../api/client'

/**
 * Tombol upload PDF KHS di input bar.
 * Hanya ditampilkan untuk role mahasiswa.
 * Setelah upload selesai, secara otomatis mengirim pesan ke agen.
 */
export default function KhsUploadButton({ onUploadDone }) {
  const inputRef = useRef(null)

  const handleChange = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return

    try {
      const res = await api.uploadKhs(file)
      const message = `Tolong analisis KHS saya dari file ini: ${res.file_path}`
      onUploadDone(message)
    } catch (err) {
      onUploadDone(`[Gagal upload KHS: ${err.message}]`)
    }

    // Reset input agar file yang sama bisa diupload lagi
    e.target.value = ''
  }

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept=".pdf"
        className="hidden"
        onChange={handleChange}
      />
      <button
        type="button"
        className="btn-icon"
        title="Upload KHS (PDF)"
        onClick={() => inputRef.current?.click()}
      >
        📎
      </button>
    </>
  )
}
