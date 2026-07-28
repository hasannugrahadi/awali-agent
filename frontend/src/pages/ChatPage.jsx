import { useState, useEffect, useRef } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { FaBars, FaPaperPlane } from 'react-icons/fa'
import { useAuth } from '../hooks/useAuth'
import { useChat } from '../hooks/useChat'
import { useSessions } from '../hooks/useSessions'
import Sidebar from '../components/Sidebar'
import MessageBubble from '../components/MessageBubble'
import ThinkingIndicator from '../components/ThinkingIndicator'
import HitlConfirmModal from '../components/HitlConfirmModal'
import KhsUploadButton from '../components/KhsUploadButton'

export default function ChatPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { user, logout } = useAuth()
  const { messages, sessionId, sessionTitle, streaming, statusMessage, hitl, sendMessage, resolveHitl, startNewChat, loadSession } = useChat(user)
  const { sessions, openSession, upsertSession, renameSession, deleteSession } = useSessions(user)

  const [input, setInput] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 768)

  const messagesEndRef = useRef(null)
  const textareaRef = useRef(null)

  // Redirect ke login jika belum login
  useEffect(() => {
    if (!user) navigate('/login')
  }, [user, navigate])

  // Load session hasil klik dari sidebar halaman lain
  useEffect(() => {
    if (location.state?.newChat) {
      startNewChat()
      navigate('/chat', { replace: true, state: null })
      return
    }

    const targetSessionId = location.state?.sessionId
    if (targetSessionId && targetSessionId !== sessionId) {
      loadSession(targetSessionId)
      navigate('/chat', { replace: true, state: null })
    }
  }, [location.state, sessionId, loadSession, navigate, startNewChat])

  // Auto-scroll ke bawah saat pesan baru masuk
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streaming])

  // Simpan session ke riwayat saat session_id pertama kali muncul
  useEffect(() => {
    upsertSession(sessionId, sessionTitle)
  }, [sessionId, sessionTitle, upsertSession])

  const resizeTextarea = () => {
    const textarea = textareaRef.current
    if (!textarea) return

    textarea.style.height = 'auto'
    const lineHeight = parseFloat(window.getComputedStyle(textarea).lineHeight) || 22
    const verticalPadding = 8
    const maxHeight = (lineHeight * 3) + verticalPadding
    const nextHeight = Math.min(textarea.scrollHeight, maxHeight)
    textarea.style.height = `${nextHeight}px`
    textarea.style.overflowY = textarea.scrollHeight > maxHeight ? 'auto' : 'hidden'
  }

  useEffect(() => {
    resizeTextarea()
  }, [input])

  const handleSend = () => {
    const text = input.trim()
    if (!text || streaming) return
    setInput('')
    requestAnimationFrame(resizeTextarea)
    sendMessage(text)
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const closeSidebarOnMobile = () => {
    if (window.innerWidth <= 768) {
      setSidebarOpen(false)
    }
  }

  const handleNewChat = () => {
    startNewChat()
    navigate('/chat', { replace: true, state: null })
    closeSidebarOnMobile()
  }

  const lastMessage = messages[messages.length - 1]
  const isReceivingText = lastMessage?.role === 'assistant' && lastMessage?.content.length > 0
  
  const roleBadge = user?.role === 'dosen_wali' ? 'Dosen Wali' : 'Mahasiswa'
  const displayName = user?.display_name || user?.nama_mahasiswa || user?.nama_dosen_wali || user?.nama

  return (
    <div className="chat-layout">
      <Sidebar
        sessions={sessions}
        currentSessionId={sessionId}
        onNewChat={handleNewChat}
        onSelectSession={(id) => {
          openSession(id)
          closeSidebarOnMobile()
        }}
        onRenameSession={renameSession}
        onDeleteSession={async (id) => {
          await deleteSession(id)
          if (id === sessionId) startNewChat()
        }}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      {/* Area utama chat */}
      <div className="chat-main">
        {/* Header */}
        <header className="chat-header">
          <button
            className="btn-icon"
            onClick={() => setSidebarOpen(prev => !prev)}
            title={sidebarOpen ? 'Tutup sidebar' : 'Buka sidebar'}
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

        {/* Area pesan */}
        <div className="chat-messages">
          {messages.length === 0 && (
            <div className="chat-empty">
              <h2>Halo, selamat datang!</h2>
              <p>Saya Awali, asisten pendamping perwalian. Ada yang bisa saya bantu?</p>
              <div className="chat-suggestions">
                {user?.role === 'mahasiswa' ? (
                  <>
                    <button className="suggestion-chip" onClick={() => sendMessage('Lihatkan jadwal perwalian saya')}>
                      Jadwal perwalian
                    </button>
                    <button className="suggestion-chip" onClick={() => sendMessage('Ada pengumuman apa dari dosen wali?')}>
                      Pengumuman
                    </button>
                  </>
                ) : (
                  <>
                    <button className="suggestion-chip" onClick={() => sendMessage('Tampilkan daftar mahasiswa bimbingan saya')}>
                      Daftar mahasiswa
                    </button>
                    <button className="suggestion-chip" onClick={() => sendMessage('Lihatkan jadwal perwalian')}>
                      Jadwal perwalian
                    </button>
                    <button className="suggestion-chip" onClick={() => sendMessage('Buat pengumuman untuk mahasiswa bimbingan')}>
                      Buat pengumuman
                    </button>
                  </>
                )}
              </div>
            </div>
          )}

          {messages.map(msg => (
            <MessageBubble key={msg.id} role={msg.role} content={msg.content} timestamp={msg.createdAt} />
          ))}

          {streaming && !isReceivingText && (
            <ThinkingIndicator message={statusMessage} />
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input bar */}
        <div className="chat-input-bar">
          <div className="chat-input-wrap">
            {user?.role === 'mahasiswa' && (
              <KhsUploadButton onUploadDone={(msg) => sendMessage(msg)} />
            )}
            <textarea
              ref={textareaRef}
              className="chat-input"
              placeholder="Ketik pesan..."
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={1}
              disabled={streaming || !!hitl}
            />
            <button
              className="btn-send"
              onClick={handleSend}
              disabled={!input.trim() || streaming || !!hitl}
              title="Kirim pesan"
            >
              <FaPaperPlane aria-hidden="true" />
            </button>
          </div>
          <p className="chat-input-hint">
            AI dapat membuat kesalahan, pastikan untuk selalu memeriksa kembali.
          </p>
        </div>
      </div>

      {/* HITL Modal */}
      <HitlConfirmModal
        hitl={hitl}
        onApprove={() => resolveHitl('approve')}
        onReject={() => resolveHitl('reject')}
      />
    </div>
  )
}
