import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

function getKhsFileMessage(content) {
  const prefix = 'Tolong analisis KHS saya dari file ini: '
  if (!content.startsWith(prefix)) return null

  const filePath = content.slice(prefix.length).trim()
  const fileName = filePath.split('/').pop()?.replace(/^[a-f0-9]{32}_/, '') || 'KHS.pdf'

  return {
    text: 'Tolong analisis KHS saya dari file ini:',
    title: fileName,
    subtitle: 'Kartu Hasil Studi PDF',
  }
}

export default function MessageBubble({ role, content, timestamp }) {
  const isUser = role === 'user'
  const khsFile = isUser ? getKhsFileMessage(content) : null

  return (
    <div className={`msg-row ${isUser ? 'msg-row--user' : 'msg-row--ai'}`}>
      {!isUser && (
        <div className="msg-avatar">A</div>
      )}
      <div className={`msg-bubble ${isUser ? 'msg-bubble--user' : 'msg-bubble--ai'}`}>
        {khsFile ? (
          <div className="file-message">
            <p>{khsFile.text}</p>
            <div className="file-message-card">
              <div className="file-message-icon">PDF</div>
              <div className="file-message-meta">
                <span className="file-message-title">{khsFile.title}</span>
                <span className="file-message-subtitle">{khsFile.subtitle}</span>
              </div>
            </div>
          </div>
        ) : (
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {content}
          </ReactMarkdown>
        )}
        {timestamp && (
          <div className="msg-time" style={{ fontSize: '11px', opacity: 0.7, marginTop: '4px', textAlign: 'right' }}>
            {new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })}
          </div>
        )}
      </div>
    </div>
  )
}
