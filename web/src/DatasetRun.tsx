import { useEffect, useState } from 'react'
import { artifactUrl, checkRun, getRun, type Run } from './api'

const batchSize = 24

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : String(error)
}

export function recallRun(generator: string): string | null {
  try {
    return sessionStorage.getItem(`synthdata.run.${generator}`)
  } catch {
    return null
  }
}

export function rememberRun(generator: string, id: string) {
  try {
    sessionStorage.setItem(`synthdata.run.${generator}`, id)
  } catch {
    // The run is still accessible in this view when tab storage is unavailable.
  }
}

function Files({ run }: { run: Run }) {
  const [filter, setFilter] = useState('')
  const [limit, setLimit] = useState(batchSize)
  const paths = run.artifacts ?? []
  const query = filter.toLowerCase().trim()
  const matches = query ? paths.filter(path => path.toLowerCase().includes(query)) : paths
  return <section className="studio-files">
    <div className="studio-card-title"><h3>Generated files</h3><span className="studio-count">{paths.length} files</span></div>
    <label>Filter files
      <input type="search" placeholder="Search file paths" value={filter} onChange={event => {
        setFilter(event.target.value)
        setLimit(batchSize)
      }} />
    </label>
    <ul>{matches.slice(0, limit).map(path => <li key={path}>
      <a href={artifactUrl(run.id, path)} download><span>{path}</span><span aria-hidden="true">↓</span></a>
    </li>)}</ul>
    {!matches.length && <p className="studio-muted">No matching files.</p>}
    {matches.length > limit && <button type="button" className="studio-btn" onClick={() => setLimit(limit + batchSize)}>Show more files</button>}
  </section>
}

export function DatasetRun({ id, checkable, onPending }: {
  id: string; checkable: boolean; onPending: (pending: boolean) => void
}) {
  const [run, setRun] = useState<Run | null>(null)
  const [pollError, setPollError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [checkError, setCheckError] = useState('')
  const [report, setReport] = useState<Record<string, unknown> | null>(null)
  const [checking, setChecking] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const latest = await getRun(id, controller.signal)
        if (controller.signal.aborted) return
        setRun(latest)
        const active = latest.status === 'running' || latest.status === 'queued'
        onPending(active)
        if (active) timer = setTimeout(poll, 1200)
      } catch (error) {
        if (!controller.signal.aborted) {
          setPollError(errorMessage(error))
          onPending(false)
        }
      }
    }
    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [id, attempt, onPending])

  function refreshStatus() {
    setPollError('')
    setAttempt(value => value + 1)
  }

  async function check() {
    setChecking(true)
    setCheckError('')
    try {
      setReport(await checkRun(id))
      refreshStatus()
    } catch (error) {
      setCheckError(errorMessage(error))
    } finally {
      setChecking(false)
    }
  }

  return <section className="studio-panel studio-run" aria-label="Dataset run">
    <div className="studio-panel-body">
      <div className="studio-card-title"><h2>Dataset run</h2><span className="studio-status" data-status={run?.status} role="status">{run?.status ?? 'Loading status'}</span></div>
      <p className="studio-run-id">Run <a href={`/runs/${encodeURIComponent(id)}`} target="_blank" rel="noreferrer">{id}</a></p>
      {pollError && <div className="studio-notice" role="alert">{pollError} <button className="studio-text-button" type="button" onClick={refreshStatus}>Retry status</button></div>}
      {run?.status === 'failed' && <p className="studio-notice" role="alert">{run.error || 'Generation failed.'}</p>}
      {run?.status === 'succeeded' && <>
        {checkable && <div className="studio-check">
          <button type="button" className="studio-btn" disabled={checking} onClick={check}>{checking ? 'Checking dataset…' : 'Check dataset'}</button>
          {report && <details className="studio-details"><summary>{report.passed === true ? 'Recoverability check passed' : report.passed === false ? 'Recoverability check failed' : 'Recoverability results'}</summary>
            <pre>{JSON.stringify(report, null, 2)}</pre></details>}
          {checkError && <p className="studio-notice" role="alert">{checkError}</p>}
        </div>}
        <Files run={run} />
      </>}
    </div>
  </section>
}
