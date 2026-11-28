export interface GeneratorSummary {
  name: string
  title: string
  description: string
  tags: string[]
  applications?: string[]
  thumbnail: string | null
  thumbnail_alt?: string | null
}

export interface EditorField {
  path: string
  label?: string
  widget?: string
}

export interface GeneratorDetail extends GeneratorSummary {
  version: string
  quick_settings: { path: string; label: string }[]
  presets: string[]
  writers: string[]
  default_writer: string
  capabilities: string[]
  settings_schema: Record<string, unknown>
  editor?: {
    groups: { title: string; fields: EditorField[] }[]
    extension?: string
  }
}

export type Design = Record<string, unknown>
export type RunAction = 'pause' | 'resume' | 'cancel'
export interface Run {
  id: string
  status: 'queued' | 'running' | 'pausing' | 'paused' | 'cancelling' | 'cancelled' | 'failed' | 'succeeded'
  progress?: { completed: number; total: number }
  artifacts?: string[]
  extension?: { frames: number; fps: number }
  error?: string
}

export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

async function request(path: string, init?: RequestInit) {
  const response = await fetch(path, init)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    const message = Array.isArray(detail) ? detail.map(item => item.msg).join(', ') : detail
    throw new ApiError(response.status, typeof message === 'string' ? message : `Request failed (HTTP ${response.status}).`)
  }
  return response
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  return (await request(path, init)).json()
}

function post(body: unknown): RequestInit {
  return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

export const getCatalog = (signal?: AbortSignal) => json<GeneratorSummary[]>('/catalog', { signal })
export const getGenerator = (name: string, signal?: AbortSignal) =>
  json<GeneratorDetail>(`/generators/${encodeURIComponent(name)}`, { signal })

export function getPreset(name: string, preset: string, signal?: AbortSignal) {
  const id = preset.startsWith(name + '/') ? preset.slice(name.length + 1) : preset
  return json<Design>(`/generators/${encodeURIComponent(name)}/presets/${encodeURIComponent(id)}`, { signal })
}

export const validateDesign = (design: Design) => json<unknown>('/validate', post({ design }))
export const previewDesign = async (design: Design, animated: boolean) =>
  (await request(animated ? '/preview/animation' : '/preview', post({ design }))).blob()
export const startRun = (design: Design, writer: string) => json<Run>('/runs', post({ design, writer }))
export const extendRun = (id: string, targetFrames: number) =>
  json<Run>(`/runs/${encodeURIComponent(id)}/extend`, post({ target_frames: targetFrames }))
export const getRun = (id: string, signal?: AbortSignal) => json<Run>(`/runs/${encodeURIComponent(id)}`, { signal })
export const controlRun = (id: string, action: RunAction) => json<Run>(`/runs/${encodeURIComponent(id)}/${action}`, { method: 'POST' })
export const checkRun = (id: string) => json<Record<string, unknown>>(`/runs/${encodeURIComponent(id)}/check`, { method: 'POST' })
export const artifactUrl = (id: string, path: string) =>
  `/runs/${encodeURIComponent(id)}/artifacts/${path.split('/').map(encodeURIComponent).join('/')}`
