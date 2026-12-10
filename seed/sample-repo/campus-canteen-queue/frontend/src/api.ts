const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export type TokenOut = { token_id: number; number: number; counter_id: number; eta_minutes: number | null }

export async function placeOrder(body: {
  counter_id: number
  phone: string
  otp: string
  lines: { menu_item_id: number; quantity: number }[]
}): Promise<TokenOut> {
  const res = await fetch(`${BASE}/orders`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (res.status === 429) throw new Error('You already have 3 open orders')
  if (!res.ok) throw new Error((await res.json()).detail ?? 'Order failed')
  return res.json()
}

export const currentToken = async (counterId: number) => {
  const res = await fetch(`${BASE}/tokens/${counterId}/current`)
  return res.json() as Promise<{ counter_id: number; number: number | null }>
}

export const serveToken = async (tokenId: number, jwt: string) => {
  const res = await fetch(`${BASE}/tokens/${tokenId}/serve`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${jwt}` },
  })
  if (!res.ok) throw new Error((await res.json()).detail)
  return res.json()
}

export const boardStreamUrl = `${BASE}/board/stream`
