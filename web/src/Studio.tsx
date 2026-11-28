import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { extendRun, getPreset, previewDesign, startRun, validateDesign, type Design, type GeneratorDetail, type Run } from './api'
import DesignControls, { parseDraft } from './DesignControls'
import { DatasetRun, errorMessage, recallRun, rememberRun } from './DatasetRun'
import './studio.css'

const Workflow = lazy(() => import('./Workflow'))
const extensions = { hologram: lazy(() => import('./HologramControls')) }

function extensionFor(name?: string) {
  return name && Object.hasOwn(extensions, name) ? extensions[name as keyof typeof extensions] : null
}

function TimeLapsePreview({ src, generator }: { src: string; generator: GeneratorDetail }) {
  const [playing, setPlaying] = useState(() => !window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [loaded, setLoaded] = useState(false)
  const firstFrame = useRef<HTMLCanvasElement>(null)

  function captureFirstFrame(image: HTMLImageElement) {
    const canvas = firstFrame.current
    if (!canvas) return
    canvas.width = image.naturalWidth
    canvas.height = image.naturalHeight
    // Drawing an animated image on a canvas uses its default (first) frame.
    canvas.getContext('2d')?.drawImage(image, 0, 0)
    setLoaded(true)
  }

  return <figure className="studio-image rendered">
    <img hidden={!playing} src={src} onLoad={event => captureFirstFrame(event.currentTarget)}
      alt={`Generated time-lapse of the current ${generator.title} design`} />
    <canvas hidden={playing} ref={firstFrame} role="img" aria-label={`First frame of the current ${generator.title} design`} />
    <figcaption className="studio-playback">
      <button type="button" disabled={!loaded} onClick={() => setPlaying(value => !value)}>
        {playing ? 'Show first frame' : 'Play time-lapse'}
      </button>
      <a href={src} target="_blank" rel="noreferrer">View full size ↗</a>
      <a href={src} download={`${generator.name}-preview.gif`}>Download preview GIF ↓</a>
    </figcaption>
  </figure>
}

function shortPreset(id: string) {
  return id.split('/').pop() ?? id
}

function initialPreset(generator: GeneratorDetail) {
  return generator.presets.find(id => shortPreset(id) === 'small') ?? generator.presets[0] ?? ''
}

type EditProps = {
  generator: GeneratorDetail
  preset: string
  writer: string
  onWriterChange: (format: string) => void
  onSubmit: (design: Design, writer: string) => Promise<void>
  pendingRun: boolean
}

function Editor({ generator, preset, writer, onWriterChange, onSubmit, pendingRun, initial }: EditProps & { initial: Design }) {
  const Extension = extensionFor(generator.editor?.extension)
  const hasControls = Boolean(Extension || generator.editor?.groups.length || generator.quick_settings?.length)
  const [mode, setMode] = useState<'controls' | 'json'>(hasControls ? 'controls' : 'json')
  const [draft, setDraft] = useState(() => JSON.stringify(initial, null, 2))
  const [importName, setImportName] = useState('')
  const importInput = useRef<HTMLInputElement>(null)
  const [activity, setActivity] = useState<null | 'validating' | 'previewing'>(null)
  const [validated, setValidated] = useState(false)
  const [error, setError] = useState('')
  const [preview, setPreview] = useState<string | null>(null)
  const [showFlow, setShowFlow] = useState(false)
  const revision = useRef(0)
  const parsed = useMemo(() => parseDraft(draft), [draft])
  const design = parsed.design
  const invalid = parsed.error || (design?.generator !== generator.name ? `The design must select ${generator.name}.` : '')
  const can = (capability: string) => generator.capabilities.includes(capability)
  const animated = can('animation')

  function saveDesign() {
    const url = URL.createObjectURL(new Blob([draft, '\n'], { type: 'application/json' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `${generator.name}-design.json`
    document.body.append(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  useEffect(() => () => { revision.current += 1 }, [])
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview) }, [preview])

  function edit(text: string) {
    revision.current += 1
    setDraft(text)
    setPreview(null)
    setValidated(false)
    setError('')
    setActivity(null)
  }

  async function loadDesign(file: File) {
    const token = ++revision.current
    setError('')
    setActivity(null)
    try {
      const text = await file.text()
      if (revision.current !== token) return
      const imported = parseDraft(text)
      if (!imported.design) throw new Error(imported.error ?? 'Invalid design JSON.')
      if (imported.design.generator !== generator.name) throw new Error(`Choose a design with generator set to ${generator.name}.`)
      edit(text)
      setImportName(file.name)
    } catch (reason) {
      if (revision.current === token) setError(errorMessage(reason))
    }
  }

  async function runAction(action: 'validate' | 'preview' | 'generate') {
    if (!design || invalid) return
    const token = revision.current
    setError('')
    try {
      if (action === 'generate') {
        await onSubmit(design, writer)
      } else if (action === 'validate') {
        setActivity('validating')
        await validateDesign(design)
        if (revision.current === token) setValidated(true)
      } else {
        setActivity('previewing')
        const image = await previewDesign(design, animated)
        if (revision.current === token) {
          setPreview(URL.createObjectURL(image))
          setValidated(true)
        }
      }
    } catch (reason) {
      if (revision.current === token) setError(errorMessage(reason))
    } finally {
      if (revision.current === token) setActivity(null)
    }
  }

  return <>
    <div className="studio-columns">
      <section className="studio-editor" aria-labelledby="settings-heading">
        <div className="studio-design-heading">
          <h2 id="settings-heading">Design settings</h2>
          <button type="button" className="studio-text-button" onClick={() => importInput.current?.click()}>Import JSON</button>
          <input ref={importInput} hidden type="file" aria-label="Import design JSON" accept=".json,application/json" onChange={event => {
            const file = event.currentTarget.files?.[0]
            event.currentTarget.value = ''
            if (file) void loadDesign(file)
          }} />
        </div>
        {importName && <p className="studio-source" role="status">Imported {importName}</p>}
        {hasControls && <div className="studio-mode" role="group" aria-label="Design editor">
          <button type="button" aria-pressed={mode === 'controls'} disabled={!!invalid && mode === 'json'} onClick={() => setMode('controls')}>Controls</button>
          <button type="button" aria-pressed={mode === 'json'} onClick={() => setMode('json')}>Edit full design JSON</button>
        </div>}
        {mode === 'json' ? <div className="studio-json">
          <textarea aria-label="Full design JSON" spellCheck={false} value={draft} onChange={event => edit(event.target.value)} />
          <a className="studio-schema" href={`/generators/${encodeURIComponent(generator.name)}`} target="_blank" rel="noreferrer">View settings schema and defaults ↗</a>
        </div> : design && (Extension
          ? <Suspense fallback={<p role="status">Loading controls…</p>}><Extension design={design} schema={generator.settings_schema} onEdit={value => edit(JSON.stringify(value, null, 2))} /></Suspense>
          : <DesignControls generator={generator} design={design} onEdit={value => edit(JSON.stringify(value, null, 2))} />)}
        {(invalid || error) && <p className="studio-notice" role="alert">{error || invalid}</p>}
        <div className="studio-output">
          <label className="studio-format">Output format
            <select value={writer} onChange={event => onWriterChange(event.target.value)}>{generator.writers.map(format => <option key={format}>{format}</option>)}</select>
          </label>
          {can('generate') && <button type="button" className="studio-btn studio-btn-primary" disabled={!!invalid || !!activity || pendingRun || !writer} onClick={() => runAction('generate')}>
            Generate dataset
          </button>}
        </div>
        <div className="studio-actions studio-design-actions">
          <button type="button" className="studio-text-button" disabled={!!invalid} onClick={saveDesign}>Save design</button>
          {pendingRun && <button type="button" className="studio-text-button" onClick={() => document.getElementById('dataset-run')?.focus()}>View run controls</button>}
          {can('validate') && <button type="button" className="studio-text-button" disabled={!!invalid || !!activity} onClick={() => runAction('validate')}>
            {activity === 'validating' ? 'Validating…' : 'Validate design'}
          </button>}
          {validated && <span className="studio-valid" role="status">Design valid</span>}
        </div>
      </section>
      <section className="studio-preview" aria-labelledby="preview-heading">
        <div className="studio-panel-body">
          <div className="studio-card-title"><h2 id="preview-heading">Preview</h2>
            {can('preview') && <button type="button" className="studio-btn" disabled={!!invalid || !!activity} onClick={() => runAction('preview')}>
              {activity === 'previewing' ? 'Rendering…' : animated ? 'Render time-lapse' : 'Render preview'}
            </button>}
          </div>
        </div>
        {preview && animated ? <TimeLapsePreview key={preview} src={preview} generator={generator} /> : <figure className={preview ? 'studio-image rendered' : 'studio-image'}>
          {preview || generator.thumbnail
            ? <img src={preview ?? generator.thumbnail ?? ''} alt={preview ? `Generated preview of the current ${generator.title} design` : generator.thumbnail_alt || `Example output of ${generator.title}`} />
            : <div className="studio-placeholder">Render your design to see a preview.</div>}
          {(preview || generator.thumbnail) && <figcaption>{preview ? <a href={preview} download={`${generator.name}-preview.png`}>Download preview PNG ↓</a> : 'Example output · render to see your design'}</figcaption>}
        </figure>}
        <div className="studio-panel-body studio-flow-container">
          <details className="studio-details" onToggle={event => setShowFlow(event.currentTarget.open)}>
            <summary>Generation workflow</summary>
            {showFlow && <Suspense fallback={<p>Loading workflow…</p>}><Workflow preset={importName || shortPreset(preset)} generator={generator.title} writer={writer} /></Suspense>}
          </details>
        </div>
      </section>
    </div>
  </>
}

function PresetEditor(props: EditProps) {
  const { generator, preset } = props
  const [loaded, setLoaded] = useState<Design | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    if (!preset) return
    const controller = new AbortController()
    getPreset(generator.name, preset, controller.signal).then(design => {
      if (!controller.signal.aborted) setLoaded(design)
    }).catch(reason => {
      if (!controller.signal.aborted) setError(errorMessage(reason))
    })
    return () => controller.abort()
  }, [generator.name, preset, attempt])
  if (error) return <div className="studio-notice" role="alert">{error} <button className="studio-text-button" type="button" onClick={() => { setError(''); setAttempt(value => value + 1) }}>Retry preset</button></div>
  if (preset && !loaded) return <p role="status" className="studio-muted">Loading preset…</p>
  return <Editor {...props} initial={loaded ?? { generator: generator.name }} />
}

function GeneratorWorkspace({ generator }: { generator: GeneratorDetail }) {
  const [preset, setPreset] = useState(() => initialPreset(generator))
  const [writer, setWriter] = useState(generator.default_writer)
  const [id, setId] = useState(() => recallRun(generator.name))
  const [pending, setPending] = useState(Boolean(id))
  const pendingRequest = useRef(false)
  const newRun = useRef<string | null>(null)
  useEffect(() => {
    if (id && newRun.current === id) {
      document.getElementById('dataset-run')?.focus()
      newRun.current = null
    }
  }, [id])

  async function beginRun(request: () => Promise<Run>) {
    if (pendingRequest.current || pending) return
    pendingRequest.current = true
    setPending(true)
    try {
      const run = await request()
      rememberRun(generator.name, run.id)
      newRun.current = run.id
      setId(run.id)
    } catch (error) {
      setPending(false)
      throw error
    } finally {
      pendingRequest.current = false
    }
  }

  return <section className="studio" aria-labelledby="studio-heading">
    <a className="studio-back" href="#/">← Generator catalog</a>
    <header className="studio-intro">
      <div><h1 id="studio-heading">{generator.title}</h1><p>{generator.description}</p></div>
      {generator.presets.length > 0 && <div className="studio-preset"><label>Starter preset
        <select value={preset} onChange={event => setPreset(event.target.value)}>{generator.presets.map(name => <option value={name} key={name}>{shortPreset(name)}</option>)}</select>
      </label></div>}
    </header>
    <PresetEditor key={preset} generator={generator} preset={preset} writer={writer} onWriterChange={setWriter} onSubmit={(design, format) => beginRun(() => startRun(design, format))} pendingRun={pending} />
    {id && <DatasetRun key={id} id={id} checkable={generator.capabilities.includes('check')} progressUnit={generator.capabilities.includes('animation') ? 'frames' : 'sites'} onPending={setPending} onExtend={target => beginRun(() => extendRun(id, target))} />}
  </section>
}

export default function Studio({ generator }: { generator: GeneratorDetail }) {
  return <GeneratorWorkspace key={generator.name} generator={generator} />
}
