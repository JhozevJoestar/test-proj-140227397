import { useState, type FormEvent, type ReactNode } from 'react'
import { ArrowDownToLine, ArrowRight, ArrowUpRight, Boxes, ChartNoAxesCombined, CircleHelp,
  Coins, LockKeyhole, Package, Play, Plus, Store, Users, Wallet } from 'lucide-react'
import { number, rubles, stageNames, type State, type Shop, type Product } from './api'
import { FinanceChart, ProductIcon, Scene } from './components'

export type Run = (path: string, body: unknown, success: string, method?: 'POST' | 'PUT') => void
export interface GameProps {
  state: State
  shop: Shop
  busy: boolean
  run: Run
}

export function Submit({ busy, children }: { busy: boolean; children: ReactNode }) {
  return <button className="button primary" disabled={busy}>{children}</button>
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field">{label}{children}</label>
}

export function Heading({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="heading"><div><h1>{title}</h1>{children && <p>{children}</p>}</div></div>
}

export function Dashboard({ state, shop, busy, run, navigate }: GameProps & {
  navigate: (page: string) => void
}) {
  const stage = stageNames[state.stage - 1]
  const [days, setDays] = useState(1)
  const metrics = [
    { label: 'Баланс точки', value: rubles(shop.balance), icon: Wallet, tone: 'green', sub: 'Доступно для покупок' },
    { label: 'Выручка', value: rubles(shop.metrics.revenue), icon: ChartNoAxesCombined, tone: 'blue', sub: 'За всё время' },
    { label: 'Чистая прибыль', value: rubles(shop.metrics.profit), icon: Coins, tone: 'gold', sub: 'За всё время' },
    { label: 'Покупатели', value: number(shop.metrics.buyers), icon: Users, tone: 'purple', sub: 'За последнюю симуляцию дня' },
  ]
  return <>
    <Heading title="Обзор бизнеса">Управляйте торговой точкой и развивайте собственную сеть.</Heading>
    <div className="hero">
      <div className="hero-copy">
        <span className="hero-kicker"><Store size={14} /> {stage.toUpperCase()}</span>
        <h2>{shop.name}</h2>
        <p>Пополняйте склад, устанавливайте цены и открывайте новые торговые точки.</p>
        <div className="hero-actions">
          <button className="button cream" onClick={() => navigate('trade')}><Plus size={17} /> Закупить товары</button>
          <button className="button hero-link" onClick={() => navigate('growth')}>Развитие <ArrowRight size={17} /></button>
        </div>
      </div>
      <Scene stage={state.stage} />
    </div>
    <div className="metrics">
      {metrics.map(({ label, value, icon: Icon, tone, sub }) => <article className="metric" key={label}>
        <span className={'metric-icon ' + tone}><Icon size={20} /></span>
        <span className="metric-label">{label}</span><strong>{value}</strong><small>{sub}</small>
      </article>)}
    </div>
    <div className="dashboard-row">
      <section className="panel"><div className="panel-title"><div><h2>Финансовая динамика</h2>
        <p>Выручка и прибыль за симулированные дни</p></div>
        <button className="icon-button" aria-label="Открыть аналитику" onClick={() => navigate('finance')}><ArrowUpRight size={19} /></button></div>
        <FinanceChart days={shop.days} />
      </section>
      <section className="panel"><div className="panel-title"><div><h2>Игровое время</h2>
        <p>Текущий день · {state.day}</p></div><span className="metric-icon green"><Play size={19} /></span></div>
        <div className="segments" aria-label="Длительность симуляции">
          {[1, 7, 30, 90].map(value => <button key={value} aria-pressed={value === days}
            onClick={() => setDays(value)}>{value} дн.</button>)}
        </div>
        <button className="button primary full" disabled={busy}
          onClick={() => {
            if (days < 30 || window.confirm('Симулировать ' + days + ' игровых дней? Операции будут сохранены.'))
              run('/simulate', { days }, 'Симуляция завершена.')
          }}><Play size={16} /> Симулировать</button>
        <div className="soft-note"><CircleHelp size={17} /> В симуляцию входят покупки клиентов, автозакупки, расходы и адаптация спроса.</div>
      </section>
    </div>
  </>
}

export function Shops({ state, shop, choose, navigate }: GameProps & {
  choose: (id: number) => void; navigate: (page: string) => void
}) {
  return <>
    <Heading title="Магазины">У каждой точки свой баланс, склад и правила закупки.</Heading>
    <div className="tile-grid">{state.shops.map(item => <article className="panel shop-card" key={item.id}>
      <span className="metric-icon green"><Store size={22} /></span>
      <h2>{item.name}</h2><p>Открыт в игровой день {item.opened_day}</p>
      <strong>{rubles(item.balance)}</strong><small>{number(item.metrics.units)} ед. товара</small>
      <button className="button secondary" onClick={() => { choose(item.id); navigate('overview') }}>
        {item.id === shop.id ? 'Открыть обзор' : 'Выбрать точку'} <ArrowRight size={16} />
      </button>
    </article>)}</div>
    <button className="button primary" onClick={() => navigate('growth')}><Plus size={17} /> Открытие филиала</button>
  </>
}

export function Stockroom({ state, shop, busy, run }: GameProps) {
  const [category, setCategory] = useState('')
  const [filter, setFilter] = useState('')
  const [selected, setSelected] = useState<Product>()
  const stock = selected && shop.inventory.find(row => row.product_id === selected.id)
  const products = state.products.filter(p => (!category || p.category === category)
    && p.name.toLocaleLowerCase('ru').includes(filter.trim().toLocaleLowerCase('ru')))
  return <>
    <Heading title="Товары и склад">{number(shop.metrics.units)} из {number(state.parameters.capacity)} мест занято ·
      стоимость запасов {rubles(shop.metrics.inventory_value)}</Heading>
    <div className="toolbar">
      <Field label="Поиск товара"><input value={filter} onChange={event => setFilter(event.target.value)} placeholder="Название товара" /></Field>
      <Field label="Категория"><select value={category} onChange={event => setCategory(event.target.value)}>
        <option value="">Все категории</option>
        {[...new Set(state.products.map(p => p.category))].map(name => <option key={name}>{name}</option>)}
      </select></Field>
    </div>
    {selected && stock && <section className="panel">
      <div className="panel-title"><h2>Ассортимент · {selected.name}</h2>
        <button className="button secondary" onClick={() => setSelected(undefined)}>Закрыть</button></div>
      <form className="form-row" key={selected.id} onSubmit={event => {
        event.preventDefault()
        const data = new FormData(event.currentTarget)
        run('/shops/' + shop.id + '/products/' + selected.id,
          { price: data.get('price'), active: data.has('active') }, 'Ассортимент обновлён.', 'PUT')
      }}>
        <Field label="Розничная цена, ₽"><input name="price" type="number" step=".01" min="1" max="10000" required defaultValue={stock.price} /></Field>
        <label className="check"><input name="active" type="checkbox" defaultChecked={stock.active} /> В ассортименте</label>
        <Submit busy={busy}>Сохранить</Submit>
      </form>
    </section>}
    {!products.length && <div className="empty panel">По этому запросу товаров нет.</div>}
    <div className="tile-grid">{products.map(product => {
      const row = shop.inventory.find(item => item.product_id === product.id)
      if (!row) return null
      const locked = product.tier > state.stage
      return <article className="panel product-card" key={product.id}>
        <div className="panel-title"><ProductIcon icon={product.icon} />
          <span className={'tag ' + (row.qty ? 'positive-tag' : '')}>{locked ? <LockKeyhole size={13} /> : null}
            {locked ? stageNames[product.tier - 1] : !row.active ? 'Отключён' : row.qty + ' ед.'}</span></div>
        <h2>{product.name}</h2><p>{product.category}</p>
        <dl className="inline-stats"><div><dt>Закупка</dt><dd>{rubles(product.cost)}</dd></div>
          <div><dt>Продажа</dt><dd>{rubles(row.price)}</dd></div>
          <div><dt>База / множитель</dt><dd>{number(product.base)} / ×{number(row.factor)}</dd></div></dl>
        <button className="button secondary" disabled={locked} onClick={() => {
          setSelected(product)
          window.scrollTo({ top: 0, behavior: 'smooth' })
        }}>Настроить товар</button>
      </article>
    })}</div>
  </>
}

export function Trade({ state, shop, run, busy }: GameProps) {
  const [side, setSide] = useState<'buy' | 'sell'>('buy')
  const [choice, setChoice] = useState(0)
  const [quantity, setQty] = useState('10')
  const products = state.products.filter(p => p.tier <= state.stage &&
    shop.inventory.some(row => row.product_id === p.id && row.active))
  const product = products.find(p => p.id === choice) ?? products[0]
  const row = shop.inventory.find(item => item.product_id === product?.id)
  const unit = side === 'buy' ? product?.cost : row?.price
  return <>
    <Heading title="Закупки и продажи">Проводите операции вручную по выбранной торговой точке.</Heading>
    <section className="panel">
      <div className="segments trade-tabs">
        <button aria-pressed={side === 'buy'} onClick={() => setSide('buy')}><ArrowDownToLine size={17} /> Закупка</button>
        <button aria-pressed={side === 'sell'} onClick={() => setSide('sell')}><ArrowUpRight size={17} /> Продажа</button>
      </div>
      {product && row ? <form onSubmit={event => {
        event.preventDefault()
        run('/trades/' + side, { shop_id: shop.id, product_id: product.id, quantity: Number(quantity) },
          side === 'buy' ? 'Товар принят на склад.' : 'Продажа проведена.')
      }}>
        <div className="form-row">
          <Field label="Товар"><select value={product.id} onChange={event => setChoice(Number(event.target.value))}>
            {products.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></Field>
          <Field label="Количество"><input type="number" value={quantity} min="1" max="4000" required
            onChange={event => setQty(event.target.value)} /></Field>
          <Submit busy={busy}>{side === 'buy' ? 'Закупить товар' : 'Провести продажу'}</Submit>
        </div>
        <div className="soft-note"><Package size={18} /> На складе {row.qty} ед. · цена {rubles(unit ?? '0')} / ед. ·
          сумма {rubles(Number(unit) * Number(quantity))}</div>
      </form> : <div className="empty">Добавьте хотя бы один товар в ассортимент.</div>}
    </section>
  </>
}

export function Growth({ state, busy, run }: GameProps) {
  const p = state.parameters
  const head = state.shops[0]
  const enoughForBranch = Math.round(Number(head.balance) * 100) >=
    Math.round(Number(p.branch_cost) * 100) + Math.round(Number(p.branch_float) * 100)
  return <>
    <Heading title="Развитие бизнеса">Улучшайте формат торговли, увеличивайте склад и открывайте филиалы.</Heading>
    <div className="tile-grid">
      {stageNames.map((name, index) => <article className={'panel stage-card ' + (state.stage === index + 1 ? 'current-stage' : '')} key={name}>
        <span className="metric-icon green">{index === 0 ? <Store /> : index === 1 ? <Package /> : <Boxes />}</span>
        <h2>{name}</h2><p>{['Базовый ассортимент и склад на 500 единиц.',
          'Больше посетителей, новые товары и склад на 1 600 единиц.',
          'До ' + p.max_shops + ' точек, полный каталог и склад на 4 000 единиц для каждой точки.'][index]}</p>
        <span className="tag">{state.stage > index + 1 ? 'Пройдено' : state.stage === index + 1 ? 'Текущий этап' : 'Доступно при развитии'}</span>
      </article>)}
    </div>
    {state.stage === 1 && <section className="panel"><h2>Улучшить ларёк</h2>
      <p>Доступно с {p.upgrade_day}-го дня. Со счёта основной точки спишется {rubles(p.upgrade_cost)}.</p>
      <button className="button primary" disabled={busy || state.day < p.upgrade_day || Number(head.balance) < Number(p.upgrade_cost)}
        onClick={() => {
          if (window.confirm('Оплатить улучшение ларька?')) run('/upgrade', undefined, 'Ларёк вырос до магазина.')
        }}>Улучшить до магазина</button>
    </section>}
    <section className="panel"><h2>Открыть филиал</h2>
      <p>Доступно магазину с {p.branch_day}-го дня. Открытие стоит {rubles(p.branch_cost)}, ещё {rubles(p.branch_float)} поступят на счёт филиала.</p>
      {state.shops.length >= p.max_shops && <p>Достигнут лимит торговых точек.</p>}
      <form className="form-row" onSubmit={event => {
        event.preventDefault()
        const name = new FormData(event.currentTarget).get('name')
        if (window.confirm('Открыть торговую точку «' + name + '»?')) run('/branches', { name }, 'Филиал открыт.')
      }}>
        <Field label="Название филиала"><input name="name" required maxLength={60} placeholder="Например, у парка" /></Field>
        <Submit busy={busy || state.stage < 2 || state.day < p.branch_day || state.shops.length >= p.max_shops
          || !enoughForBranch}>Открыть филиал</Submit>
      </form>
    </section>
  </>
}

export function Settings({ state, shop, busy, run }: GameProps) {
  function cash(event: FormEvent<HTMLFormElement>, transfer: boolean) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const amount = form.get('amount')
    if (!window.confirm((transfer ? 'Перевести ' : 'Вывести ') + rubles(String(amount)) + '?')) return
    const base = { shop_id: shop.id, amount }
    if (transfer) run('/transfer', { ...base, target_id: Number(form.get('target')) }, 'Средства переведены.')
    else run('/withdraw', base, 'Средства выведены на личный счёт.')
  }
  return <>
    <Heading title="Настройки">Профиль владельца и управление средствами.</Heading>
    <section className="panel">
      <h2>Профиль</h2>
      <form className="form-row" onSubmit={event => {
        event.preventDefault()
        run('/player', { name: new FormData(event.currentTarget).get('name') }, 'Имя сохранено.', 'PUT')
      }}>
        <Field label="Имя владельца"><input name="name" defaultValue={state.player.name} required maxLength={60} /></Field>
        <Submit busy={busy}>Сохранить</Submit>
      </form>
    </section>
    <section className="panel">
      <h2>Личный счёт · {rubles(state.player.personal)}</h2><p>Вывод со счёта точки «{shop.name}».</p>
      <form className="form-row" onSubmit={event => cash(event, false)}>
        <Field label="Сумма, ₽"><input type="number" name="amount" min=".01" step=".01" required /></Field>
        <Submit busy={busy}>Вывести средства</Submit>
      </form>
    </section>
    {state.shops.length > 1 && <section className="panel">
      <h2>Перевод между точками</h2><p>Отправитель · {shop.name}</p>
      <form className="form-row" onSubmit={event => cash(event, true)}>
        <Field label="Получатель"><select name="target">
          {state.shops.filter(item => item.id !== shop.id).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></Field>
        <Field label="Сумма, ₽"><input type="number" name="amount" min=".01" step=".01" required /></Field>
        <Submit busy={busy}>Перевести</Submit>
      </form>
    </section>}
    <section className="panel"><h2>Документация API</h2><a className="button secondary" href="/api/docs">Открыть Swagger <ArrowUpRight size={16} /></a></section>
  </>
}
