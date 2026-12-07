import { afterEach, describe, expect, it, vi } from 'vitest'
import { change, params, request } from './api'

afterEach(() => vi.unstubAllGlobals())

describe('клиент игрового API', () => {
  it('передаёт ключ идемпотентности и сумму без преобразования в число', async () => {
    const fetch = vi.fn(async () => new Response(JSON.stringify({ day: 1, replayed: false })))
    vi.stubGlobal('fetch', fetch)
    await change('/withdraw', 'POST', { shop_id: 1, amount: '17.05' }, 'request-id')
    const [url, init] = (fetch.mock.calls as unknown as [string, RequestInit][])[0]
    expect(url).toBe('/api/withdraw')
    expect(new Headers(init.headers).get('Idempotency-Key')).toBe('request-id')
    expect(JSON.parse(String(init.body)).amount).toBe('17.05')
  })

  it('кодирует поиск и оставляет невыбранные фильтры пустыми', () => {
    const query = new URLSearchParams(params({ search: 'Молоко & чай', page: 2, kind: '' }))
    expect(query.get('search')).toBe('Молоко & чай')
    expect(query.get('page')).toBe('2')
    expect(query.has('kind')).toBe(false)
  })

  it('показывает сообщение об ошибке сервера', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(
      JSON.stringify({ detail: 'Недостаточно товара на складе.' }), { status: 409 },
    )))
    await expect(request('/state')).rejects.toMatchObject({
      status: 409, message: 'Недостаточно товара на складе.',
    })
  })
})
