import { useEffect, useState, type ReactNode } from 'react'
import { Apple, ArrowLeft, ArrowRight, Candy, Coffee, Cookie, Croissant, Droplet, Egg, Milk, Package, Soup, Wheat } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { number, request, rubles, type Day } from './api'

const icons = { apple: Apple, bread: Croissant, egg: Egg, water: Droplet, tea: Coffee,
  rice: Soup, candy: Candy, cookie: Cookie, potato: Wheat, milk: Milk }

export function ProductIcon({ icon }: { icon: string }) {
  const Icon = icons[icon as keyof typeof icons] ?? Package
  return <span className="product-icon"><Icon size={22} aria-hidden="true" /></span>
}

export function useQuery<T>(path: string, revision = 0) {
  const [data, setData] = useState<{ path: string; value: T }>()
  const [error, setError] = useState<{ path: string; message: string }>()
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setError(undefined)
    request<T>(path, { signal: controller.signal })
      .then(value => setData({ path, value }))
      .catch(cause => {
        if (!controller.signal.aborted) setError({ path, message: cause.message })
      })
    return () => controller.abort()
  }, [path, revision, attempt])
  return {
    data: data?.path === path ? data.value : undefined,
    error: error?.path === path ? error.message : undefined,
    retry: () => setAttempt(value => value + 1),
  }
}

export function QueryView<T>({ query, children }: {
  query: ReturnType<typeof useQuery<T>>
  children: (value: T) => ReactNode
}) {
  if (query.error) return <div className="empty" role="alert">{query.error}
    <button className="button secondary" onClick={query.retry}>Повторить запрос</button></div>
  if (query.data === undefined) return <div className="empty" role="status">Загрузка данных…</div>
  return <>{children(query.data)}</>
}

export function Pager({ page, total, limit, onPage }: {
  page: number; total: number; limit: number; onPage: (page: number) => void
}) {
  const pages = Math.max(1, Math.ceil(total / limit))
  return <div className="pager">
    <span>Страница {page} из {pages} · записей {number(total)}</span>
    <div>
      <button className="icon-button" disabled={page <= 1} aria-label="Предыдущая страница"
        onClick={() => onPage(page - 1)}><ArrowLeft size={17} /></button>
      <button className="icon-button" disabled={page >= pages} aria-label="Следующая страница"
        onClick={() => onPage(page + 1)}><ArrowRight size={17} /></button>
    </div>
  </div>
}

export function FinanceChart({ days }: { days: Day[] }) {
  if (!days.length) return <div className="empty chart-empty">Проведите игровой день, чтобы увидеть динамику.</div>
  return <div className="chart" role="img" aria-label="График выручки и прибыли по игровым дням">
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={days.map(day => ({ day: day.day, revenue: Number(day.revenue), profit: Number(day.profit) }))}
        margin={{ left: 3, right: 12, top: 10, bottom: 4 }}>
        <CartesianGrid vertical={false} stroke="#e8ece6" />
        <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fontSize: 11 }} />
        <YAxis width={67} tickLine={false} axisLine={false} tick={{ fontSize: 11 }} tickFormatter={rubles} />
        <Tooltip formatter={value => rubles(Number(value))} labelFormatter={value => 'День ' + value} />
        <Line dataKey="revenue" name="Выручка" stroke="#237957" strokeWidth={2.5} dot={days.length === 1} />
        <Line dataKey="profit" name="Прибыль" stroke="#d68c40" strokeWidth={2.5} dot={days.length === 1} />
      </LineChart>
    </ResponsiveContainer>
  </div>
}

export function Scene({ stage }: { stage: number }) {
  const accent = stage === 1 ? '#eea751' : stage === 2 ? '#f0ce7e' : '#9ee1ba'
  const facade = stage === 1 ? '#f3e2be' : stage === 2 ? '#f4d293' : '#b7dec6'
  return <svg className="scene" viewBox="0 0 510 290" role="img" aria-label="Иллюстрация торговой точки и покупателей">
    <defs>
      <pattern id="scene-grid" width="22" height="22" patternUnits="userSpaceOnUse">
        <path d="M22 0H0V22" fill="none" stroke="#a8e0bb" strokeOpacity=".12" />
      </pattern>
    </defs>
    <path d="M5 0H510V290H5Z" fill="url(#scene-grid)" />
    <ellipse cx="273" cy="248" rx="211" ry="31" fill="#112d25" />
    <path d="M87 220 279 175 467 218 279 267Z" fill="#85a58b" />
    <path d="M87 220v8l192 47 188-49v-8l-188 49Z" fill="#527563" />
    {stage === 3 && <g opacity=".8">
      <path d="M347 96h101v109H347Z" fill="#7fb497" />
      <path d="M338 96h118l-12-19h-96Z" fill="#bcdec4" />
      <path d="M372 123h48v54h-48Z" fill="#254e42" />
      <path d="M370 151h50m-24-28v54" stroke="#d1eee0" strokeWidth="4" />
    </g>}
    <path d="M157 79 207 50h161l-43 29Z" fill="#fff0cf" />
    <path d="M325 79 368 50v152l-43 31Z" fill="#ad946e" />
    <path d="M157 79h168v154H157Z" fill={facade} />
    <path d="M157 79v154h168" fill="none" stroke="#e1cba5" strokeWidth="4" />
    <path d="M188 88h106v25H188Z" fill="#234a38" />
    <text x="241" y="106" textAnchor="middle" fill="#f3f4db" fontSize="13" fontWeight="800" letterSpacing="2">
      {stage === 1 ? 'ПРОДУКТЫ' : stage === 2 ? 'МАГАЗИН' : 'МАРКЕТ'}
    </text>
    <path d="M168 119h155l11 30H149Z" fill={accent} />
    <path d="m174 119-13 30h18l10-30m14 0-5 30h19l2-30m15 0v30h19l-2-30m16 0 5 30h19l-8-30m15 0 10 30h18l-13-30"
      fill="#fff1cd" />
    <path d="M149 149h185v10H149Z" fill="#b27840" />
    <path d="M173 162h84v48h-84zm97 0h40v69h-40z" fill="#274d43" />
    <path d="M178 169h74v31h-74zm99 0h26v34h-26z" fill="#9bbbb2" />
    <path d="M178 190h74m-37-22v34" stroke="#e6efcc" strokeWidth="2" />
    <circle cx="281" cy="212" r="2" fill="#f5d774" />
    <path d="M332 115 358 98v44l-26 16Z" fill="#698b79" />
    <path d="M173 202h84v8h-84Z" fill="#725638" />
    <g className="scene-person"><ellipse cx="128" cy="242" rx="14" ry="4" fill="#254d3f" />
      <circle cx="126" cy="190" r="8" fill="#e1b695" />
      <path d="M119 199h14l4 24h-20Z" fill="#e5aa60" />
      <path d="m122 223-2 15m10-15 4 15" stroke="#24463e" strokeWidth="5" strokeLinecap="round" />
      <path d="M134 222h12l-2 13h-9Z" fill="#e5d5ad" /></g>
    <g className="scene-person second"><ellipse cx="382" cy="245" rx="16" ry="4" fill="#254d3f" />
      <circle cx="382" cy="193" r="8" fill="#d59a70" />
      <path d="M374 202h15l5 23h-24Z" fill="#bd7868" />
      <path d="m376 225-1 16m11-16 5 16" stroke="#233d39" strokeWidth="5" strokeLinecap="round" /></g>
    <path d="M92 207h15l-3 15h-9Zm313-2h15l-3 15h-9Z" fill="#c68563" />
    <path d="M100 210v-23m0 15-8-8m8 4 8-8m305 19v-23m0 14-8-8m8 4 8-8"
      fill="none" stroke="#a3d192" strokeWidth="4" strokeLinecap="round" />
  </svg>
}
