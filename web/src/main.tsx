import { lazy, StrictMode, Suspense, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { createRoot } from 'react-dom/client'
import { getCatalog, getGenerator, type GeneratorDetail, type GeneratorSummary } from './api'
import Catalog from './Catalog'
import { galleryMode, siteAsset } from './siteAsset'
import './site.css'

const Studio = import.meta.env.MODE === 'gallery' ? null : lazy(() => import('./Studio'))
const Gallery = import.meta.env.MODE === 'gallery' ? lazy(() => import('./Gallery')) : null
const INSTALL = Symbol('install')

function subscribe(listener: () => void) {
  window.addEventListener('hashchange', listener)
  return () => window.removeEventListener('hashchange', listener)
}

function readRoute() {
  const hash = window.location.hash
  if (hash === '' || hash === '#' || hash === '#/') return ''
  if (galleryMode && hash === '#/install') return INSTALL
  const match = /^#\/generators\/([^/]+)$/.exec(hash)
  try {
    return match ? decodeURIComponent(match[1]) : null
  } catch {
    return null
  }
}

type PageData = { generator: GeneratorDetail } | { catalog: GeneratorSummary[] }

function Page({ name }: { name: string }) {
  const [data, setData] = useState<PageData | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    const result = name
      ? getGenerator(name, signal).then(generator => ({ generator }))
      : getCatalog(signal).then(catalog => ({ catalog }))
    result.then(page => {
      if (!signal.aborted) {
        setData(page)
        document.title = `${'generator' in page ? page.generator.title : 'Generator catalog'} · Fovea Lab`
      }
    }).catch(reason => {
      if (!signal.aborted) setError(reason instanceof Error ? reason.message : String(reason))
    })
    return () => controller.abort()
  }, [name, attempt])

  if (error) return <section className="site-message" role="alert">
    <h1>{name ? 'Couldn’t open this generator' : 'Couldn’t load the catalog'}</h1>
    <p>{error}</p>
    <button onClick={() => { setError(''); setAttempt(n => n + 1) }}>Try again</button>
    {name && <a href="#/">Browse all generators</a>}
  </section>
  if (!data) return <p className="site-message" role="status">Loading {name ? 'generator' : 'generators'}…</p>
  if ('catalog' in data) return <Catalog generators={data.catalog} />
  return Studio && <Suspense fallback={<p className="site-message" role="status">Opening generator…</p>}><Studio generator={data.generator} /></Suspense>
}

function App() {
  const name = useSyncExternalStore(subscribe, readRoute)
  const previousRoute = useRef(name)
  useEffect(() => {
    window.scrollTo(0, 0)
    if (galleryMode && previousRoute.current !== name) {
      document.getElementById('content')?.focus({ preventScroll: true })
    }
    previousRoute.current = name
  }, [name])
  return <>
    <a href="#content" className="skip-link" onClick={event => {
      event.preventDefault()
      document.getElementById('content')?.focus()
    }}>Skip to content</a>
    <header className="site-header"><div className="site-header-inner">
      <a className="wordmark" href="#/" aria-label={galleryMode ? undefined : 'Fovea Lab SynthData home'}>
        <img src={siteAsset('fovea.svg')} width="32" height="32" alt="" />
        <strong>Fovea Lab</strong><span className="product-name">SynthData</span>
      </a>
      <nav aria-label="Primary">
        <a href="#/" aria-current={name === '' ? 'page' : undefined}>Catalog</a>
        {galleryMode
          ? <a href="#/install" aria-current={name === INSTALL ? 'page' : undefined}>Install</a>
          : <a href="/docs">API docs <span aria-hidden="true">↗</span></a>}
      </nav>
    </div></header>
    <main id="content" tabIndex={-1}>
      {name === null ? <section className="site-message"><h1>Page not found</h1><a href="#/">Browse all generators</a></section>
        : Gallery ? <Suspense fallback={<p className="site-message" role="status">Loading gallery…</p>}>
          <Gallery name={name === INSTALL ? '' : name} install={name === INSTALL} />
        </Suspense> : name !== INSTALL && <Page key={name} name={name} />}
    </main>
  </>
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
