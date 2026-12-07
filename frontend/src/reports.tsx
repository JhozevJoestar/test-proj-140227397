import { useState } from 'react'
import { CircleCheck, RotateCcw, ShieldCheck } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { labels, number, params, request, rubles, type DemandEvent, type HistoryRow, type Kind, type Rule, type RuleEvent } from './api'
import { FinanceChart, Pager, QueryView, useQuery } from './components'
import { Field, Heading, Submit, type GameProps } from './game'

export function History({ shop, revision }: Pick<GameProps, 'shop'> & { revision: number }) {
  const [filters, setFilters] = useState({ search: '', kind: '', source: '', sort: 'time', order: 'desc' })
  const [page, setPage] = useState(1)
  const limit = 25
  const query = useQuery<{ items: HistoryRow[]; total: number }>('/history?' + params({
    shop: shop.id, ...filters, page, limit,
  }), revision)
  const update = (key: keyof typeof filters, value: string) => {
    setFilters(current => ({ ...current, [key]: value }))
    setPage(1)
  }
  return <>
    <Heading title="История операций">Журнал точки «{shop.name}».</Heading>
    <div className="toolbar">
      <Field label="Поиск"><input maxLength={80} placeholder="Товар или номер" value={filters.search} onChange={event => update('search', event.target.value)} /></Field>
      <Field label="Тип"><select value={filters.kind} onChange={event => update('kind', event.target.value)}>
        <option value="">Все операции</option>
        {Object.entries(labels).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
      </select></Field>
      <Field label="Источник"><select value={filters.source} onChange={event => update('source', event.target.value)}>
        <option value="">Все источники</option><option value="manual">Ручные</option><option value="automatic">Автоматические</option>
      </select></Field>
      <Field label="Сортировка"><select value={filters.sort} onChange={event => update('sort', event.target.value)}>
        <option value="time">По времени</option><option value="amount">По сумме</option><option value="type">По типу</option>
      </select></Field>
      <Field label="Порядок"><select value={filters.order} onChange={event => update('order', event.target.value)}>
        <option value="desc">По убыванию</option><option value="asc">По возрастанию</option>
      </select></Field>
    </div>
    <section className="panel table-panel"><QueryView query={query}>{({ items, total }) => <>
      {items.length ? <div className="table-scroll"><table>
        <thead><tr>{['№', 'Время', 'Операция', 'Товар', 'Кол-во', 'Цена', 'Сумма', 'Баланс Δ', 'Склад Δ', 'Источник']
          .map(name => <th key={name}>{name}</th>)}</tr></thead>
        <tbody>{items.map(row => <tr key={row.id}>
          <td>{row.id}</td><td>День {row.day} · ход {row.tick}<small>{new Date(row.created).toLocaleString('ru-RU')}</small></td>
          <td>{labels[row.kind as Kind]}</td><td>{row.product ?? '—'}</td>
          <td>{row.line?.qty ?? '—'}</td><td>{row.line ? rubles(row.line.price) : '—'}</td>
          <td>{rubles(row.amount)}</td><td className={Number(row.delta) > 0 ? 'positive' : 'negative'}>{rubles(row.delta)}</td>
          <td>{row.line?.stock_delta ?? '—'}</td><td>{row.source === 'manual' ? 'Ручной' : 'Авто'}</td>
        </tr>)}</tbody>
      </table></div> : <div className="empty">Операций по выбранным условиям нет.</div>}
      <Pager page={page} total={total} limit={limit} onPage={setPage} />
    </>}</QueryView></section>
  </>
}

interface Reconciliation {
  ok: boolean
  differences: { label: string; expected: string | number; actual: string | number }[]
}

export function Finance({ shop, state }: GameProps) {
  const [period, setPeriod] = useState(30)
  const [reconciliation, setReconciliation] = useState<Reconciliation>()
  const [checking, setChecking] = useState(false)
  const [error, setError] = useState('')
  const m = shop.metrics
  const totals: [string, string, string][] = [
    ['Баланс точки', shop.balance, 'Стартовый капитал точки + все изменения баланса'],
    ['Выручка', m.revenue, 'Сумма розничных продаж'],
    ['Закупки', m.purchases, 'Сумма ручных и автоматических закупок'],
    ['Себестоимость продаж', m.cogs, 'Стоимость проданных единиц по средневзвешенной оценке'],
    ['Операционные расходы', m.operating, 'Сумма начисленных расходов за игровые дни'],
    ['Чистая прибыль', m.profit, 'Выручка − себестоимость − операционные расходы'],
    ['Стоимость запасов', m.inventory_value, 'Стоимость поступлений − себестоимость продаж'],
    ['Личные деньги', state.player.personal, 'Сумма выводов из всех торговых точек'],
    ['Расширение', m.expansion, 'Вложения в улучшение и открытие точек'],
  ]
  return <>
    <Heading title="Финансовая аналитика">Итоги точки «{shop.name}» за всё время.</Heading>
    <div className="tile-grid">{totals.map(([title, value, formula]) => <article className="panel figure" key={title}>
      <span>{title}</span><strong>{rubles(value)}</strong><small>{formula}</small>
    </article>)}</div>
    <section className="panel"><div className="panel-title"><div><h2>Динамика точки</h2><p>Продажи и расходы симулированных дней</p></div>
      <Field label="Период"><select value={period} onChange={event => setPeriod(Number(event.target.value))}>
        {[7, 30, 90].map(days => <option value={days} key={days}>{days} дн.</option>)}
      </select></Field></div><FinanceChart days={shop.days.slice(-period)} />
    </section>
    <section className="panel">
      <div className="panel-title"><div><h2>Сверка с журналом</h2>
        <p>Проверяет балансы, личные деньги, количество и стоимость запасов по всем точкам.</p></div>
        <button className="button primary" disabled={checking} onClick={async () => {
          setChecking(true)
          setReconciliation(undefined)
          setError('')
          try { setReconciliation(await request<Reconciliation>('/reconcile')) }
          catch (cause) { setError(cause instanceof Error ? cause.message : 'Не удалось выполнить сверку.') }
          finally { setChecking(false) }
        }}><ShieldCheck size={17} /> {checking ? 'Проверяем…' : 'Сверить'}</button>
      </div>
      {error && <div className="soft-note negative" role="alert">{error}</div>}
      {reconciliation?.ok && <div className="soft-note positive" role="status"><CircleCheck size={18} /> Расхождений нет.</div>}
      {reconciliation && !reconciliation.ok && <ul className="discrepancies">
        {reconciliation.differences.map((row, index) => <li key={index}>{row.label} · журнал {row.expected} · учёт {row.actual}</li>)}
      </ul>}
    </section>
  </>
}

export function Automation({ state, shop, busy, run, revision }: GameProps & { revision: number }) {
  const products = state.products.filter(item => item.tier <= state.stage)
  const [productId, setProduct] = useState(products[0].id)
  const query = useQuery<{ rules: Rule[]; events: RuleEvent[] }>('/automation?' + params({ shop: shop.id }), revision)
  function productName(id?: number) { return state.products.find(item => item.id === id)?.name ?? 'Товар' }
  return <>
    <Heading title="Автоматизация">Точка «{shop.name}» · одна попытка закупки на правило в игровой день.</Heading>
    <QueryView query={query}>{({ rules, events }) => {
      const current = rules.find(rule => rule.product_id === productId)
      return <>
        <section className="panel"><h2>Правило закупки</h2>
          <form className="form-row" key={[productId, current?.minimum, current?.quantity, current?.maximum, current?.active].join(':')} onSubmit={event => {
            event.preventDefault()
            const data = new FormData(event.currentTarget)
            run('/shops/' + shop.id + '/rules/' + productId, {
              minimum: Number(data.get('minimum')), quantity: Number(data.get('quantity')),
              maximum: data.get('maximum'), active: data.has('active'),
            }, 'Правило сохранено. Результат проверки появится в журнале.', 'PUT')
          }}>
            <Field label="Товар"><select value={productId} onChange={event => setProduct(Number(event.target.value))}>
              {products.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
            </select></Field>
            <Field label="Остаток ниже"><input name="minimum" type="number" min="1" max="4000" defaultValue={current?.minimum ?? 10} required /></Field>
            <Field label="Заказать, ед."><input name="quantity" type="number" min="1" max="4000" defaultValue={current?.quantity ?? 30} required /></Field>
            <Field label="Лимит, ₽"><input name="maximum" type="number" min=".01" step=".01" defaultValue={current?.maximum ?? '3000'} required /></Field>
            <label className="check"><input name="active" type="checkbox" defaultChecked={current?.active ?? true} /> Активно</label>
            <Submit busy={busy}>Сохранить</Submit>
          </form>
        </section>
        <section className="panel"><h2>Сохранённые правила</h2>
          {rules.length ? <div className="rule-list">{rules.map(rule => <button key={rule.id} className="rule-row"
            onClick={() => { setProduct(rule.product_id); window.scrollTo({ top: 0, behavior: 'smooth' }) }}>
            <strong>{productName(rule.product_id)}</strong><span>Ниже {rule.minimum} → {rule.quantity} ед. · до {rubles(rule.maximum)}</span>
            <span className="tag">{rule.active ? 'Активно' : 'Выключено'}</span>
          </button>)}</div> : <div className="empty">Сохранённых правил пока нет.</div>}
        </section>
        <section className="panel table-panel"><div className="table-title"><h2>Журнал автоматизации</h2><p>Последние 100 попыток закупок.</p></div>
          {events.length ? <div className="table-scroll"><table><thead><tr>
            {['День', 'Товар', 'Решение', 'Остаток', 'Деньги', 'Операция'].map(label => <th key={label}>{label}</th>)}
          </tr></thead><tbody>{events.map(row => <tr key={row.id}>
            <td>{row.day}</td><td>{productName(rules.find(rule => rule.id === row.rule_id)?.product_id)}</td>
            <td>{row.reason}</td><td>{row.stock_before} → {row.stock_after}</td>
            <td>{rubles(row.balance_delta)}</td><td>{row.operation_id ? '№ ' + row.operation_id : 'Отклонена'}</td>
          </tr>)}</tbody></table></div> : <div className="empty">Условия закупки пока не возникали.</div>}
        </section>
      </>
    }}</QueryView>
  </>
}

export function Adaptation({ shop, state, run, busy, revision }: GameProps & { revision: number }) {
  const [selected, setSelected] = useState(state.products[0].id)
  const [page, setPage] = useState(1)
  const product = state.products.find(p => p.id === selected) ?? state.products[0]
  const stock = shop.inventory.find(item => item.product_id === product.id)
  const limit = 30
  const query = useQuery<{ items: DemandEvent[]; total: number }>('/adaptation?' + params({
    shop: shop.id, product: product.id, page, limit,
  }), revision)
  const config = state.parameters.adaptation
  return <>
    <Heading title="Адаптация спроса">Спрос в точке «{shop.name}» обновляется по результатам симулированных дней.</Heading>
    <section className="panel">
      <div className="panel-title"><Field label="Товар"><select value={selected} onChange={event => {
        setSelected(Number(event.target.value)); setPage(1)
      }}>{state.products.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></Field>
      <button className="button secondary" disabled={busy} onClick={() => {
        if (window.confirm('Сбросить адаптацию всех товаров точки «' + shop.name + '»?'))
          run('/shops/' + shop.id + '/adaptation/reset', undefined, 'Параметры спроса сброшены.')
      }}><RotateCcw size={16} /> Сбросить адаптацию</button></div>
      <dl className="inline-stats demand-stats">
        <div><dt>Базовый спрос</dt><dd>{number(product.base)}</dd></div>
        <div><dt>Исходный множитель</dt><dd>×1</dd></div>
        <div><dt>Текущий множитель</dt><dd>×{number(stock?.factor ?? 1)}</dd></div>
        <div><dt>Наблюдений после сброса</dt><dd>{number(stock?.samples ?? 0)}</dd></div>
      </dl>
      <p>Вес свежих данных {number(config.alpha)} · диапазон {number(config.minimum)}–{number(config.maximum)}.
        Если весь доступный запас распродан, день пропускается: фактический спрос неизвестен.</p>
    </section>
    <QueryView query={query}>{({ items, total }) => <>
      <section className="panel"><h2>Динамика множителя</h2><p>Наблюдения на текущей странице журнала.</p>
        {items.length ? <div className="chart" role="img" aria-label="График множителя спроса">
          <ResponsiveContainer width="100%" height="100%"><LineChart data={[...items].reverse().map(row => ({
            day: row.day, factor: Number(row.current),
          }))}><CartesianGrid vertical={false} stroke="#e8ece6" />
            <XAxis dataKey="day" /><YAxis domain={[Number(config.minimum), Number(config.maximum)]} />
            <Tooltip formatter={value => [number(Number(value)), 'Множитель']} labelFormatter={value => 'День ' + value} />
            <Line dataKey="factor" stroke="#237957" strokeWidth={2.5} dot={items.length === 1} />
          </LineChart></ResponsiveContainer>
        </div> : <div className="empty chart-empty">Наблюдений пока нет. Оставьте товар в наличии и проведите симуляцию.</div>}
      </section>
      <section className="panel table-panel"><div className="table-title"><h2>История наблюдений</h2></div>
        {items.length ? <div className="table-scroll"><table><thead><tr>
          {['День', 'До → после', 'Наблюдение', 'Данные и причина'].map(label => <th key={label}>{label}</th>)}
        </tr></thead><tbody>{items.map(row => <tr key={row.id}><td>{row.day}</td>
          <td>{number(row.previous)} → {number(row.current)}</td><td>{row.samples}</td><td>{row.explanation}</td></tr>)}</tbody>
        </table></div> : <div className="empty">Журнал пуст.</div>}
        <Pager page={page} total={total} limit={limit} onPage={setPage} />
      </section>
    </>}</QueryView>
  </>
}
