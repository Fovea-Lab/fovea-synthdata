import type { Design, GeneratorDetail } from './api'

function objectAt(value: unknown): value is Design {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function readPath(design: Design, path: string) {
  return path.split('.').reduce<unknown>((part, key) => objectAt(part) ? part[key] : undefined, design)
}

function withValue(design: Design, path: string[], value: number | null): Design {
  const [key, ...rest] = path
  const next = design[key]
  return { ...design, [key]: rest.length && objectAt(next) ? withValue(next, rest, value) : value }
}

export function parseDraft(raw: string): { design: Design | null; error: string | null } {
  try {
    const parsed: unknown = JSON.parse(raw)
    return objectAt(parsed)
      ? { design: parsed, error: null }
      : { design: null, error: 'Enter a JSON object for this generator.' }
  } catch (error) {
    return { design: null, error: error instanceof Error ? error.message : 'Invalid JSON.' }
  }
}

export default function DesignControls({ design, fields, onEdit }: {
  design: Design
  fields: GeneratorDetail['quick_settings']
  onEdit: (design: Design) => void
}) {
  return <div className="studio-fields">
    {fields?.map(({ path, label }) => {
      const value = readPath(design, path)
      if (value !== null && typeof value !== 'number') return null
      return <label key={path}>
        {label}
        <input type="number" step="any" value={value ?? ''}
          onChange={event => {
            const next = event.currentTarget.valueAsNumber
            onEdit(withValue(design, path.split('.'), Number.isFinite(next) ? next : null))
          }} />
      </label>
    })}
  </div>
}
