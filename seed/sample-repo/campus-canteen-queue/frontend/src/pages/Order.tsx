import { useState } from 'react'
import { placeOrder, TokenOut } from '../api'

const MENU = [
  { id: 1, name: 'Masala dosa', price: 6000 },
  { id: 2, name: 'Veg thali', price: 9000 },
  { id: 3, name: 'Filter coffee', price: 2000 },
]

export default function Order() {
  const [cart, setCart] = useState<Record<number, number>>({})
  const [phone, setPhone] = useState('')
  const [otp, setOtp] = useState('')
  const [token, setToken] = useState<TokenOut | null>(null)
  const [error, setError] = useState<string | null>(null)

  const add = (id: number) => setCart((c) => ({ ...c, [id]: (c[id] ?? 0) + 1 }))

  const submit = async () => {
    setError(null)
    try {
      const lines = Object.entries(cart).map(([id, quantity]) => ({ menu_item_id: Number(id), quantity }))
      setToken(await placeOrder({ counter_id: 1, phone, otp, lines }))
      setCart({})
    } catch (e) {
      setError((e as Error).message)
    }
  }

  if (token) {
    return (
      <main>
        <h1>Your token: {token.number}</h1>
        <p>{token.eta_minutes === null ? 'Estimating wait…' : `About ${token.eta_minutes} min`}</p>
      </main>
    )
  }
  return (
    <main>
      <h1>Order</h1>
      {MENU.map((m) => (
        <button key={m.id} onClick={() => add(m.id)}>
          {m.name} — ₹{m.price / 100} {cart[m.id] ? `× ${cart[m.id]}` : ''}
        </button>
      ))}
      <input placeholder="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
      <input placeholder="OTP" value={otp} onChange={(e) => setOtp(e.target.value)} />
      <button onClick={submit} disabled={!Object.keys(cart).length}>Place order</button>
      {error && <p role="alert">{error}</p>}
    </main>
  )
}
