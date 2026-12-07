export type Money = string
export type Kind = 'buy' | 'sell' | 'expense' | 'withdraw' | 'expand' | 'auto_buy' | 'transfer'
export const labels: Record<Kind, string> = {
  buy: 'Закупка', sell: 'Продажа', expense: 'Операционный расход', withdraw: 'Вывод средств',
  expand: 'Расширение', auto_buy: 'Автозакупка', transfer: 'Перевод',
}
export const stageNames = ['Ларёк', 'Магазин', 'Торговая сеть']

export interface Product {
  id: number
  name: string
  category: string
  icon: string
  cost: Money
  retail: Money
  base: string
  tier: number
}
export interface Stock {
  product_id: number
  qty: number
  value: Money
  price: Money
  active: boolean
  factor: string
  samples: number
}
export interface Day {
  day: number
  buyers: number
  revenue: Money
  cogs: Money
  operating: Money
  profit: Money
}
export interface Shop {
  id: number
  name: string
  balance: Money
  opened_day: number
  inventory: Stock[]
  days: Day[]
  metrics: Record<'revenue' | 'purchases' | 'cogs' | 'operating' | 'profit'
    | 'inventory_value' | 'expansion' | 'withdrawals', Money> & { units: number; buyers: number }
}
export interface State {
  day: number
  stage: number
  player: { name: string; personal: Money }
  shops: Shop[]
  products: Product[]
  parameters: {
    adaptation: Record<'alpha' | 'minimum' | 'maximum', string>
    capacity: number
    rent: Money
    upgrade_day: number
    upgrade_cost: Money
    branch_day: number
    branch_cost: Money
    branch_float: Money
    max_shops: number
  }
}
export interface HistoryRow {
  id: number
  shop: string
  created: string
  day: number
  tick: number
  kind: Kind
  source: 'manual' | 'automatic'
  amount: Money
  delta: Money
  product: string | null
  line: { qty: number; price: Money; stock_delta: number; value_delta: Money } | null
}
export interface Rule {
  id: number
  product_id: number
  minimum: number
  quantity: number
  maximum: Money
  active: boolean
  last_day: number | null
}
export interface RuleEvent {
  id: number
  rule_id: number
  operation_id: number | null
  day: number
  reason: string
  stock_before: number
  stock_after: number
  balance_delta: Money
}
export interface DemandEvent {
  id: number
  day: number
  previous: string
  current: string
  samples: number
  explanation: string
}

export const rubles = (value: string | number) => new Intl.NumberFormat('ru-RU', {
  style: 'currency', currency: 'RUB', minimumFractionDigits: 0, maximumFractionDigits: 2,
}).format(Number(value))

export const number = (value: string | number) => new Intl.NumberFormat('ru-RU', {
  maximumFractionDigits: 3,
}).format(Number(value))

export function params(values: Record<string, string | number>) {
  const entries = Object.entries(values).filter(([, value]) => value !== '')
  return new URLSearchParams(entries.map(([key, value]) => [key, String(value)])).toString()
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

let authorization = ''

export function setPassword(password: string) {
  const bytes = new TextEncoder().encode('owner:' + password)
  authorization = 'Basic ' + btoa(String.fromCharCode(...bytes))
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  headers.set('X-Game-Client', '1')
  if (authorization) headers.set('Authorization', authorization)
  const result = await fetch('/api' + path, { ...init, headers })
  const data = await result.json().catch(() => null)
  if (!result.ok || data === null) {
    throw new ApiError(result.status, data?.detail ?? 'Сервер не ответил. Попробуйте ещё раз.')
  }
  return data as T
}

export function change(path: string, method: 'PUT' | 'POST', payload: unknown, key: string) {
  return request<{ day: number; replayed: boolean }>(path, {
    method,
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  })
}
