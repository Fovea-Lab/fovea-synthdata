import { useEffect, useState } from 'react'
import { ApiError, artifactUrl, checkRun, controlRun, getRun, type Run, type RunAction } from './api'

const batchSize = 24

function activeRun(run: Run) {
  return !['succeeded', 'failed', 'cancelled'].includes(run.status)
}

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

function ExtendMovie({ settings, onExtend }: { settings: NonNullable<Run['extension']>; onExtend: (target: number) => Promise<void> }) {
  const [target, setTarget] = useState(String(settings.frames + Math.max(1, Math.round(settings.fps))))
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const frames = Number(target)
  async function extend() {
    setPending(true)
    setError('')
    try { await onExtend(frames) } catch (reason) { setError(errorMessage(reason)) } finally { setPending(false) }
  }
  return <section className="studio-extension" aria-label="Movie continuation">
    <p className="studio-muted">Current movie · {settings.frames} frames at {settings.fps} Hz</p>
    <label>Total frames after extension<input type="number" step={1} min={settings.frames + 1} value={target}
      onChange={e => setTarget(e.target.value)} /></label>
    <button type="button" className="studio-btn" disabled={pending || !Number.isSafeInteger(frames) || frames <= settings.frames}
      onClick={extend}>{pending ? 'Extending…' : 'Extend movie'}</button>
    {error && <p className="studio-notice" role="alert">{error}</p>}
  </section>
}

export function DatasetRun({ id, checkable, progressUnit, onPending, onExtend }: {
  id: string; checkable: boolean; progressUnit: 'frames' | 'sites'; onPending: (pending: boolean) => void
  onExtend: (target: number) => Promise<void>
}) {
  const [run, setRun] = useState<Run | null>(null)
  const [pollError, setPollError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [checkError, setCheckError] = useState('')
  const [report, setReport] = useState<Record<string, unknown> | null>(null)
  const [checking, setChecking] = useState(false)
  const [action, setAction] = useState<RunAction | null>(null)
  const [controlError, setControlError] = useState('')
  const [confirmCancel, setConfirmCancel] = useState(false)

  useEffect(() => {
    if (action) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const latest = await getRun(id, controller.signal)
        if (controller.signal.aborted) return
        setRun(latest)
        setPollError('')
        const active = activeRun(latest)
        onPending(active)
        if (active) timer = setTimeout(poll, 1200)
      } catch (error) {
        if (!controller.signal.aborted) {
          setPollError(errorMessage(error))
          if (error instanceof ApiError && error.status === 404) onPending(false)
          else timer = setTimeout(poll, 2000)
        }
      }
    }
    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [id, attempt, onPending, action])

  async function changeRun(requested: RunAction) {
    setAction(requested)
    setControlError('')
    setConfirmCancel(false)
    try {
      const latest = await controlRun(id, requested)
      setRun(latest)
      onPending(activeRun(latest))
    } catch (error) {
      setControlError(errorMessage(error))
    } finally {
      setAction(null)
    }
  }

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

  return <section id="dataset-run" className="studio-panel studio-run" tabIndex={-1} aria-label="Dataset run">
    <div className="studio-panel-body">
      <div className="studio-card-title"><h2>Dataset run</h2><span className="studio-status" data-status={run?.status} role="status">{run?.status ?? 'Loading status'}</span></div>
      <p className="studio-run-id">Run <a href={`/runs/${encodeURIComponent(id)}`} target="_blank" rel="noreferrer">{id}</a></p>
      {run && activeRun(run) && <>
        {run.progress && <p className="studio-run-progress">
          <progress aria-label={`Generated ${progressUnit}`} max={run.progress.total} value={run.progress.completed} />
          {run.progress.completed} of {run.progress.total} {progressUnit} generated
        </p>}
        <div className="studio-actions">
          {(run.status === 'queued' || run.status === 'running') && <button className="studio-btn" type="button" disabled={!!action} onClick={() => changeRun('pause')}>Pause</button>}
          {(run.status === 'paused' || run.status === 'pausing') && <button className="studio-btn" type="button" disabled={!!action} onClick={() => changeRun('resume')}>Resume</button>}
          {run.status !== 'cancelling' && !confirmCancel && <button className="studio-btn" type="button" disabled={!!action} onClick={() => setConfirmCancel(true)}>Cancel</button>}
          {confirmCancel && run.status !== 'cancelling' && <><span>Cancel and discard this unfinished dataset?</span>
            <button className="studio-btn" type="button" onClick={() => changeRun('cancel')}>Confirm cancel</button>
            <button className="studio-text-button" type="button" onClick={() => setConfirmCancel(false)}>Keep run</button></>}
        </div>
      </>}
      {controlError && <p className="studio-notice" role="alert">{controlError}</p>}
      {pollError && <div className="studio-notice" role="alert">{pollError} <button className="studio-text-button" type="button" onClick={refreshStatus}>Retry status</button></div>}
      {run?.status === 'failed' && <p className="studio-notice" role="alert">{run.error || 'Generation failed.'}</p>}
      {run?.status === 'succeeded' && <>
        {checkable && <div className="studio-check">
          <button type="button" className="studio-btn" disabled={checking} onClick={check}>{checking ? 'Checking dataset…' : 'Check dataset'}</button>
          {report && <details className="studio-details"><summary>{report.passed === true ? 'Recoverability check passed' : report.passed === false ? 'Recoverability check failed' : 'Recoverability results'}</summary>
            <pre>{JSON.stringify(report, null, 2)}</pre></details>}
          {checkError && <p className="studio-notice" role="alert">{checkError}</p>}
        </div>}
        {run.extension && <ExtendMovie settings={run.extension} onExtend={onExtend} />}
        <Files run={run} />
      </>}
    </div>
  </section>
}
