import { useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { GeneratorSummary } from './api'
import { galleryMode, siteAsset } from './siteAsset'
import './catalog.css'

const compare = new Intl.Collator('en', { numeric: true, sensitivity: 'base' }).compare

function searchable(value: string) {
  return value.toLowerCase().replace(/[_-]+/g, ' ').trim()
}

function subscribeFilters(listener: () => void) {
  window.addEventListener('popstate', listener)
  window.addEventListener('catalogfilterchange', listener)
  return () => {
    window.removeEventListener('popstate', listener)
    window.removeEventListener('catalogfilterchange', listener)
  }
}

function setFilters(changes: Record<string, string>) {
  const url = new URL(window.location.href)
  for (const [name, value] of Object.entries(changes)) {
    if (value) url.searchParams.set(name, value)
    else url.searchParams.delete(name)
  }
  window.history.replaceState(window.history.state, '', url)
  window.dispatchEvent(new Event('catalogfilterchange'))
}

function valuesOf(generators: GeneratorSummary[], key: 'applications' | 'tags') {
  const labels = new Map<string, string>()
  for (const generator of generators) {
    for (const label of generator[key] ?? []) labels.set(label.toLowerCase(), label)
  }
  return [...labels.values()].sort(compare)
}

function selectedLabel(param: string | null, labels: string[]) {
  const value = param?.trim() ?? ''
  return labels.find(label => label.toLowerCase() === value.toLowerCase()) ?? value
}

function CatalogCard({ generator }: { generator: GeneratorSummary }) {
  const labels = generator.applications?.length ? generator.applications : generator.tags
  const [failedImage, setFailedImage] = useState<string | null>(null)
  return <li>
    <a className="catalog-card" href={`#/generators/${encodeURIComponent(generator.name)}`}
      aria-label={galleryMode ? undefined : `Open ${generator.title}`}>
      {generator.thumbnail && generator.thumbnail !== failedImage && <div className="catalog-card__specimen">
        <img src={galleryMode ? siteAsset(generator.thumbnail) : generator.thumbnail} alt={generator.thumbnail_alt || `Sample output from ${generator.title}`}
          width="642" height="264" loading="lazy" onError={() => setFailedImage(generator.thumbnail)} />
      </div>}
      <div className="catalog-card__body">
        {labels.length > 0 && <p className="catalog-card__applications">{labels.join(' · ')}</p>}
        <h2>{generator.title}<span aria-hidden="true">↗</span></h2>
        <p className="catalog-card__description">{generator.description}</p>
      </div>
    </a>
  </li>
}

export default function Catalog({ generators }: { generators: GeneratorSummary[] }) {
  const searchInput = useRef<HTMLInputElement>(null)
  const params = new URLSearchParams(useSyncExternalStore(subscribeFilters, () => window.location.search))
  const query = params.get('q') ?? ''
  const sort = params.get('sort') ?? ''
  const applications = useMemo(() => valuesOf(generators, 'applications'), [generators])
  const tags = useMemo(() => valuesOf(generators, 'tags'), [generators])
  const application = selectedLabel(params.get('application'), applications)
  const tag = selectedLabel(params.get('tag'), tags)
  const indexed = useMemo(() => generators.map(generator => ({
    generator,
    applications: (generator.applications ?? []).map(label => label.toLowerCase()),
    tags: generator.tags.map(label => label.toLowerCase()),
    text: searchable([generator.title, generator.name, generator.description, ...generator.tags,
      ...(generator.applications ?? [])].join(' ')),
  })), [generators])
  const terms = searchable(query).split(/\s+/).filter(Boolean)
  const filtered = Boolean(terms.length || application || tag)
  const byTopic = indexed.filter(item =>
    (!tag || item.tags.includes(tag.toLowerCase())) && terms.every(term => item.text.includes(term)))
  const applicationCounts = new Map<string, number>()
  for (const item of byTopic) {
    for (const value of item.applications) {
      applicationCounts.set(value, (applicationCounts.get(value) ?? 0) + 1)
    }
  }
  const matches = byTopic.filter(item => !application || item.applications.includes(application.toLowerCase()))
    .map(item => item.generator)
  matches.sort((a, b) => {
    if (sort === 'application') {
      const byApplication = compare(a.applications?.[0] ?? '', b.applications?.[0] ?? '')
      if (byApplication) return byApplication
    }
    return sort === 'title-desc' ? compare(b.title, a.title) : compare(a.title, b.title)
  })

  function clearFilters() {
    setFilters({ q: '', application: '', tag: '' })
    searchInput.current?.focus()
  }

  return <section className="catalog" aria-labelledby="catalog-title">
    <header className="catalog-intro">
      <div>
        <h1 id="catalog-title">Generator catalog</h1>
        <p>{galleryMode
          ? 'Explore synthetic microscopy, preview an experiment, and download images with ground truth.'
          : 'Explore synthetic microscopy by application.'}</p>
      </div>
      <div role="search" aria-label="Generator catalog" className="catalog-search">
        <span className="catalog-search__icon" aria-hidden="true" />
        <input aria-label="Search generators" type="search" placeholder="Search generators or topics"
          ref={searchInput} value={query} onChange={event => setFilters({ q: event.target.value })} />
        {query && <button className="catalog-clear" aria-label="Clear search" onClick={() => {
          setFilters({ q: '' })
          searchInput.current?.focus()
        }}>×</button>}
      </div>
    </header>
    <div className="catalog-layout">
      <aside className="catalog-filters" aria-label="Filter generators">
        <div className="catalog-index">
          <h2>Applications</h2>
          <ul>
            {['', ...applications, ...(application && !applications.includes(application) ? [application] : [])].map(value => <li key={value}>
              <button type="button" aria-pressed={application === value} onClick={() => setFilters({ application: value })}>
                <span>{value || 'All applications'}</span>
                <span aria-hidden="true">{value ? applicationCounts.get(value.toLowerCase()) ?? 0 : byTopic.length}</span>
              </button>
            </li>)}
          </ul>
        </div>
        <label className="catalog-select catalog-mobile-application">
          <span>Application</span>
          <select aria-label="Application" value={application} onChange={event => setFilters({ application: event.target.value })}>
            <option value="">All applications</option>
            {application && !applications.includes(application) && <option>{application}</option>}
            {applications.map(value => <option key={value}>{value}</option>)}
          </select>
        </label>
        <label className="catalog-select catalog-topic">
          <span>Topic</span>
          <select aria-label="Topic" value={tag} onChange={event => setFilters({ tag: event.target.value })}>
            <option value="">All topics</option>
            {tag && !tags.includes(tag) && <option>{tag}</option>}
            {tags.map(value => <option key={value}>{value}</option>)}
          </select>
        </label>
      </aside>
      <div className="catalog-results">
        <div className="catalog-toolbar">
          <div className="catalog-results__status">
            <p role="status" className="catalog-count">{filtered ? `${matches.length} of ${generators.length}` : generators.length}
              {' '}{generators.length === 1 ? 'generator' : 'generators'}</p>
            {filtered && <button onClick={clearFilters} className="catalog-clear-filters">Clear filters</button>}
          </div>
          <label className="catalog-sort"><span>Sort by</span>
            <select aria-label="Sort by" value={sort === 'application' || sort === 'title-desc' ? sort : ''}
              onChange={event => setFilters({ sort: event.target.value })}>
              <option value="">Name (A–Z)</option>
              <option value="title-desc">Name (Z–A)</option>
              <option value="application">Application</option>
            </select>
          </label>
        </div>
        {matches.length ? <ul className="catalog-grid" aria-label="Generators">
          {matches.map(generator => <CatalogCard generator={generator} key={generator.name} />)}
        </ul> : <div className="catalog-empty">
          <h2>{filtered ? 'No matching generators' : 'No generators are registered yet.'}</h2>
          {filtered && <button onClick={clearFilters} className="catalog-clear-filters">Show all generators</button>}
        </div>}
      </div>
    </div>
  </section>
}
