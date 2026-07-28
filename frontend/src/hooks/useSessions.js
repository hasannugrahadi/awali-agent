import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'

export function useSessions(user) {
  const navigate = useNavigate()
  const [sessions, setSessions] = useState([])

  const refreshSessions = useCallback(async () => {
    if (!user) return
    try {
      const data = await api.getSessions(user.id_user)
      setSessions(data)
    } catch (err) {
      console.error('Gagal memuat sesi chat', err)
    }
  }, [user])

  useEffect(() => {
    refreshSessions()
  }, [refreshSessions])

  const openSession = useCallback((sessionId) => {
    navigate('/chat', { state: { sessionId } })
  }, [navigate])

  const upsertSession = useCallback((sessionId, title) => {
    setSessions(prev => {
      if (!sessionId) return prev
      const fallbackTitle = title || 'Chat baru'
      if (prev.some(s => s.id === sessionId)) {
        return prev.map(s => (
          s.id === sessionId
            ? { ...s, title: title || s.title }
            : s
        ))
      }
      return [{
        id: sessionId,
        title: fallbackTitle,
      }, ...prev]
    })
  }, [])

  const renameSession = useCallback(async (sessionId, title) => {
    if (!user) return
    const updated = await api.renameSession(sessionId, user.id_user, title)
    setSessions(prev => prev.map(s => (
      s.id === sessionId ? { ...s, title: updated.title } : s
    )))
  }, [user])

  const deleteSession = useCallback(async (sessionId) => {
    if (!user) return
    await api.deleteSession(sessionId, user.id_user)
    setSessions(prev => prev.filter(s => s.id !== sessionId))
  }, [user])

  return {
    sessions,
    setSessions,
    refreshSessions,
    openSession,
    upsertSession,
    renameSession,
    deleteSession,
  }
}
