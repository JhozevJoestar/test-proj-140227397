import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowDownUp, Boxes, BrainCircuit, CalendarDays, ChartNoAxesCombined, ChevronDown, CircleAlert,
  CircleCheck, History as HistoryIcon, LayoutGrid, LoaderCircle, Menu, Settings as SettingsIcon, Sprout, Store, Wallet, X, Zap } from 'lucide-react'
import { ApiError, change, request, rubles, setPassword, stageNames, type State } from './api'
import { Dashboard, Field, Growth, Settings, Shops, Stockroom, Submit, Trade, type GameProps } from './game'
import { Adaptation, Automation, Finance, History } from './reports'
import './styles.css'

const pages = [
  ['overview', 'Обзор бизнеса', LayoutGrid], ['shops', 'Магазины', Store], ['stock', 'Товары и склад', Boxes],
  ['trade', 'Закупки и продажи', ArrowDownUp], ['history', 'История операций', HistoryIcon],
  ['finance', 'Финансовая аналитика', ChartNoAxesCombined], ['automation', 'Автоматизация', Zap],
  ['adaptation', 'Адаптация спроса', BrainCircuit], ['growth', 'Развитие бизнеса', Sprout],
  ['settings', 'Настройки', SettingsIcon],
] as const

function currentPage() {
  const page = window.location.hash.slice(1)
  return pages.some(([key]) => key === page) ? page : 'overview'
}

function Brand() {
  return <div className="brand"><span className="brand-icon"><Store size={23} /></span>
    <div><strong>Торговый путь</strong><small>От ларька до торговой сети</small></div>
  </div>
}

function App() {
  const [state, setState] = useState<State>()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [locked, setLocked] = useState(false)
  const [busy, setBusy] = useState(false)
  const [shopId, choose] = useState(0)
  const [page, setPage] = useState(currentPage)
  const [menu, setMenu] = useState(false)
  const [revision, setRevision] = useState(0)
  const [notification, setNotification] = useState<{ ok: boolean; message: string }>()
  const inFlight = useRef(false)
  const retryKeys = useRef(new Map<string, string>())

  async function load() {
    setLoading(true)
    setError('')
    try {
      setState(await request<State>('/state'))
      setLocked(false)
      setRevision(value => value + 1)
    } catch (cause) {
      setLocked(cause instanceof ApiError && cause.status === 401)
      setError(cause instanceof Error ? cause.message : 'Не удалось загрузить игру.')
    } finally { setLoading(false) }
  }

  useEffect(() => {
    void load()
    const listener = () => {
      setPage(currentPage())
      setMenu(false)
      window.scrollTo({ top: 0 })
    }
    window.addEventListener('hashchange', listener)
    return () => window.removeEventListener('hashchange', listener)
  }, [])

  useEffect(() => {
    if (!notification?.ok) return
    const timer = window.setTimeout(() => setNotification(undefined), 4500)
    return () => window.clearTimeout(timer)
  }, [notification])

  function navigate(next: string) {
    window.location.hash = next
    setMenu(false)
  }

  const run: GameProps['run'] = async (path, body, success, method = 'POST') => {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true)
    setNotification(undefined)
    const signature = 'tycoon:pending:' + JSON.stringify([method, path, body])
    function storedKey() {
      try { return window.sessionStorage.getItem(signature) }
      catch { return null }
    }
    function clearKey() {
      retryKeys.current.delete(signature)
      try { window.sessionStorage.removeItem(signature) }
      catch { /* The in-memory key has already been cleared. */ }
    }
    try {
      const key = retryKeys.current.get(signature) ?? storedKey() ?? globalThis.crypto.randomUUID()
      retryKeys.current.set(signature, key)
      try { window.sessionStorage.setItem(signature, key) }
      catch { /* The in-memory key remains available. */ }
      const result = await change(path, method, body, key)
      clearKey()
      await load()
      setNotification({ ok: true, message: result.replayed ? 'Подтверждена ранее проведённая операция.' : success })
    } catch (cause) {
      if (cause instanceof ApiError && [400, 401, 403, 404, 409, 422].includes(cause.status)) clearKey()
      setNotification({ ok: false, message: cause instanceof Error ? cause.message : 'Операцию не удалось подтвердить.' })
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }

  if (!state || locked) return <div className="boot"><section className="panel">
    <Brand />
    {locked ? <form onSubmit={(event: FormEvent<HTMLFormElement>) => {
      event.preventDefault()
      const password = String(new FormData(event.currentTarget).get('password'))

      setPassword(password)
      void load()
    }}>
      <h1>Вход в игру</h1>
      <p>Введите пароль владельца, заданный при настройке сервера.</p>
      <Field label="Пароль"><input autoComplete="current-password" name="password" type="password" required /></Field>
      {error && <p className="negative" role="alert">{error}</p>}
      <Submit busy={loading}>{loading ? 'Проверяем…' : 'Войти'}</Submit>
    </form> : error ? <><div className="empty" role="alert">{error}</div>
      <button className="button primary" onClick={load}>Повторить запрос</button></>
      : <div className="empty" role="status"><LoaderCircle className="spinner" size={22} /> Загружаем торговую точку…</div>}
  </section></div>

  const shop = state.shops.find(item => item.id === shopId) ?? state.shops[0]
  const props: GameProps = { state, shop, busy, run }
  const screen = {
    overview: <Dashboard {...props} navigate={navigate} />,
    shops: <Shops {...props} choose={choose} navigate={navigate} />,
    stock: <Stockroom {...props} />,
    trade: <Trade {...props} />,
    history: <History shop={shop} revision={revision} />,
    finance: <Finance {...props} />,
    automation: <Automation {...props} revision={revision} />,
    adaptation: <Adaptation {...props} revision={revision} />,
    growth: <Growth {...props} />,
    settings: <Settings {...props} />,
  }[page as typeof pages[number][0]]

  return <div className="layout">
    {menu && <button className="nav-scrim" aria-label="Закрыть меню" onClick={() => setMenu(false)} />}
    <aside className={'sidebar ' + (menu ? 'open' : '')}>
      <a href="#overview" onClick={() => setMenu(false)}><Brand /></a>
      <nav aria-label="Разделы игры">
        {pages.map(([key, title, Icon]) => <a href={'#' + key} key={key} aria-current={page === key ? 'page' : undefined}
          onClick={() => setMenu(false)}><Icon size={18} /><span>{title}</span></a>)}
      </nav>
      <div className="sidebar-progress">
        <span>Этап развития</span><strong>{stageNames[state.stage - 1]}</strong>
        <div className="progress" role="progressbar" aria-label="Этап развития" aria-valuenow={state.stage}
          aria-valuemin={0} aria-valuemax={3}>
          {[1, 2, 3].map(step => <i key={step} data-done={step <= state.stage} />)}
        </div>
        <button onClick={() => navigate('growth')}>Этап {state.stage} из 3 <ChevronDown size={14} /></button>
      </div>
    </aside>
    <div className="content">
      <header className="topbar">
        <div className="topbar-group">
          <button className="icon-button mobile-menu" aria-label="Открыть меню" aria-expanded={menu}
            onClick={() => setMenu(value => !value)}><Menu size={21} /></button>
          <div className="shop-select"><Store size={17} /><select aria-label="Торговая точка" value={shop.id}
            onChange={event => choose(Number(event.target.value))}>
            {state.shops.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
          </select><ChevronDown size={14} /></div>
          <span className="day-chip"><CalendarDays size={16} /> День {state.day}</span>
        </div>
        <div className="topbar-group">
          <span className="top-cash"><Wallet size={16} /> {rubles(shop.balance)}</span>
          <button className="avatar" onClick={() => navigate('settings')} aria-label={'Настройки · ' + state.player.name}
            title={state.player.name}>{Array.from(state.player.name)[0]?.toLocaleUpperCase('ru') ?? 'В'}</button>
        </div>
      </header>
      <main className="page" key={page + ':' + shop.id} aria-busy={busy || loading}>
        {error && <div className="soft-note negative" role="alert">{error}
          <button className="button secondary" onClick={load}>Обновить данные</button></div>}
        {screen}
      </main>
    </div>
    {busy && <div className="toast" role="status"><LoaderCircle className="spinner" size={19} /> Выполняем действие…</div>}
    {!busy && notification && <div className={'toast ' + (notification.ok ? 'success-toast' : 'error-toast')}
      role={notification.ok ? 'status' : 'alert'}>
      {notification.ok ? <CircleCheck size={19} /> : <CircleAlert size={19} />}
      <span>{notification.message}</span><button aria-label="Закрыть уведомление" onClick={() => setNotification(undefined)}><X size={17} /></button>
    </div>}
  </div>
}

createRoot(document.getElementById('root')!).render(<App />)
