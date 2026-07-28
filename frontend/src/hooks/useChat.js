import { useState, useCallback, useRef } from 'react'
import { api } from '../api/client'

/**
 * Kelola seluruh logika chat:
 *  - Kirim pesan via SSE streaming
 *  - Tangani event HITL dari agen
 *  - Resume agen setelah approve/reject
 */
export function useChat(user) {
  const [messages, setMessages] = useState([])
  const [sessionId, setSessionId] = useState(null)
  const [sessionTitle, setSessionTitle] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [statusMessage, setStatusMessage] = useState('')
  const [hitl, setHitl] = useState(null) // {tool_call_id, args}
  const abortRef = useRef(null)
  const chunkQueueRef = useRef([])
  const drainTimerRef = useRef(null)
  const drainResolversRef = useRef([])

  const addMessage = (role, content) => {
    setMessages(prev => [...prev, { role, content, id: Date.now() + Math.random(), createdAt: new Date().toISOString() }])
  }

  const appendToLastAI = useCallback((chunk) => {
    setMessages(prev => {
      const last = prev[prev.length - 1]
      if (last?.role === 'assistant') {
        return [...prev.slice(0, -1), { ...last, content: last.content + chunk }]
      }
      return [...prev, { role: 'assistant', content: chunk, id: Date.now() + Math.random(), createdAt: new Date().toISOString() }]
    })
  }, [])

  const splitStreamChunk = (chunk) => {
    if (chunk.length <= 12) return [chunk]
    return chunk.match(/(\s+|[^\s]{1,12})/g) || [chunk]
  }

  const resolveDrainWaiters = useCallback(() => {
    const resolvers = drainResolversRef.current
    drainResolversRef.current = []
    resolvers.forEach(resolve => resolve())
  }, [])

  const drainQueuedChunks = useCallback(function drainQueuedChunks() {
    if (chunkQueueRef.current.length === 0) {
      drainTimerRef.current = null
      resolveDrainWaiters()
      return
    }

    const next = chunkQueueRef.current.shift()
    appendToLastAI(next)
    drainTimerRef.current = window.setTimeout(drainQueuedChunks, 18)
  }, [appendToLastAI, resolveDrainWaiters])

  const enqueueAIChunk = useCallback((chunk) => {
    chunkQueueRef.current.push(...splitStreamChunk(chunk))
    if (!drainTimerRef.current) {
      drainQueuedChunks()
    }
  }, [drainQueuedChunks])

  const waitForChunkDrain = useCallback(() => {
    if (chunkQueueRef.current.length === 0 && !drainTimerRef.current) {
      return Promise.resolve()
    }

    return new Promise(resolve => {
      drainResolversRef.current.push(resolve)
    })
  }, [])

  const clearQueuedChunks = useCallback(() => {
    chunkQueueRef.current = []
    if (drainTimerRef.current) {
      window.clearTimeout(drainTimerRef.current)
      drainTimerRef.current = null
    }
    resolveDrainWaiters()
  }, [resolveDrainWaiters])

  /**
   * Baca SSE stream dari Response body (ReadableStream)
   * dan proses setiap event yang masuk.
   */
  const readSSEStream = useCallback(async (body, onHitl) => {
    const reader = body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      // SSE terdiri dari baris "data: ...\n\n"
      const parts = buffer.split('\n\n')
      buffer = parts.pop() // simpan bagian yang belum lengkap

      for (const part of parts) {
        const line = part.trim()
        if (!line.startsWith('data:')) continue

        const raw = line.slice(5).trim()
        if (raw === '[DONE]') {
          await waitForChunkDrain()
          setStreaming(false)
          return
        }

        try {
          const payload = JSON.parse(raw)

          if (payload.session_id) {
            setSessionId(payload.session_id)
            if (payload.session_title) setSessionTitle(payload.session_title)
          } else if (payload.type === 'status') {
            setStatusMessage(payload.content || '')
          } else if (payload.content) {
            setStatusMessage('')
            enqueueAIChunk(payload.content)
          } else if (payload.type === 'hitl') {
            await waitForChunkDrain()
            setStreaming(false)
            setStatusMessage('')
            onHitl(payload)
          } else if (payload.error) {
            clearQueuedChunks()
            setStatusMessage('')
            appendToLastAI(`\n\n❌ Error: ${payload.error}`)
            setStreaming(false)
          }
        } catch {
          // bukan JSON valid, skip
        }
      }
    }
    await waitForChunkDrain()
    setStreaming(false)
  }, [appendToLastAI, clearQueuedChunks, enqueueAIChunk, waitForChunkDrain])

  const sendMessage = useCallback(async (text) => {
    if (!text.trim() || streaming) return

    addMessage('user', text)
    clearQueuedChunks()
    setStatusMessage('')
    setStreaming(true)

    try {
      const res = await fetch(api.CHAT_STREAM_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          session_id: sessionId,
          user_id: user.id_user,
        }),
        signal: abortRef.current?.signal,
      })

      if (!res.ok) {
        const err = await res.json()
        addMessage('assistant', `❌ Error: ${err.detail}`)
        setStreaming(false)
        return
      }

      await readSSEStream(res.body, (hitlPayload) => {
        setHitl(hitlPayload)
      })
    } catch (err) {
      if (err.name !== 'AbortError') {
        addMessage('assistant', `❌ Terjadi kesalahan: ${err.message}`)
      }
      setStreaming(false)
    }
  }, [streaming, sessionId, user, readSSEStream, clearQueuedChunks])

  const resolveHitl = useCallback(async (action) => {
    if (!hitl) return
    const { tool_call_id } = hitl
    setHitl(null)
    clearQueuedChunks()
    setStatusMessage('')
    setStreaming(true)

    try {
      const res = await fetch(`${api.BASE_URL}/chat/resume`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          user_id: user.id_user,
          tool_call_id,
          action,
        }),
      })

      if (!res.ok) {
        addMessage('assistant', '❌ Gagal melanjutkan percakapan.')
        setStreaming(false)
        return
      }

      await readSSEStream(res.body, () => {}) // HITL tidak bersarang
    } catch (err) {
      addMessage('assistant', `❌ ${err.message}`)
      setStreaming(false)
    }
  }, [hitl, sessionId, user, readSSEStream, clearQueuedChunks])

  const startNewChat = useCallback(() => {
    clearQueuedChunks()
    setMessages([])
    setSessionId(null)
    setSessionTitle('')
    setHitl(null)
    setStatusMessage('')
    setStreaming(false)
  }, [clearQueuedChunks])

  const loadSession = useCallback(async (session_id) => {
    if (!user) return
    try {
      setStreaming(true) // Show loading state briefly
      clearQueuedChunks()
      const msgs = await api.getSessionMessages(session_id, user.id_user)
      setMessages(msgs.map(m => ({ role: m.role, content: m.content, id: m.id, createdAt: m.created_at })))
      setSessionId(session_id)
      const firstUserMessage = msgs.find(m => m.role === 'user')
      setSessionTitle(firstUserMessage?.content || '')
      setHitl(null)
      setStatusMessage('')
    } catch (err) {
      console.error("Gagal load session", err)
    } finally {
      setStreaming(false)
    }
  }, [user, clearQueuedChunks])

  return {
    messages,
    sessionId,
    sessionTitle,
    streaming,
    statusMessage,
    hitl,
    sendMessage,
    resolveHitl,
    startNewChat,
    loadSession,
  }
}
