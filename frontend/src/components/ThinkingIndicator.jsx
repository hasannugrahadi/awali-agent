export default function ThinkingIndicator({ message }) {
  return (
    <div className="msg-row msg-row--ai">
      <div className="msg-avatar">A</div>
      <div className="msg-bubble msg-bubble--ai thinking">
        {message ? (
          <span className="thinking-text">{message}</span>
        ) : (
          <>
            <span />
            <span />
            <span />
          </>
        )}
      </div>
    </div>
  )
}
