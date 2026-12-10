import { useState } from 'react'
import { serveToken } from '../api'

export default function Staff() {
  const [jwt, setJwt] = useState(localStorage.getItem('staffJwt') ?? '')
  const [tokenId, setTokenId] = useState('')
  const [message, setMessage] = useState<string | null>(null)

  const login = async (username: string, password: string) => {
    const res = await fetch('/staff/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    if (!res.ok) return setMessage('Login failed')
    const { access_token } = await res.json()
    localStorage.setItem('staffJwt', access_token)
    setJwt(access_token)
  }

  const serveNext = async () => {
    try {
      const out = await serveToken(Number(tokenId), jwt)
      setMessage(`Served token ${out.number}`)
    } catch (e) {
      const text = (e as Error).message
      if (text === 'Session expired') setJwt('')
      setMessage(text)
    }
  }

  if (!jwt) {
    return <button onClick={() => login('counter1', 'staff-pass-1')}>Log in as counter 1</button>
  }
  return (
    <main>
      <h1>Staff</h1>
      <input value={tokenId} onChange={(e) => setTokenId(e.target.value)} placeholder="Token id" />
      <button onClick={serveNext}>Serve next</button>
      {message && <p>{message}</p>}
    </main>
  )
}
