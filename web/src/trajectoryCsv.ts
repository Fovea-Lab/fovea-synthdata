import type { Design } from './api'

const required = ['frame', 'track_id', 'material', 'x_um', 'y_um', 'z_um', 'diameter_um', 'refractive_index']
const optional = ['shape', 'angle_deg']

// Read quoted fields, escaped quotes, CRLF and a leading spreadsheet BOM.
function records(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = [], field = '', quoted = false, closed = false
  function finishField() {
    row.push(field.trim())
    field = ''
    closed = false
  }
  for (const c of text.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n')) {
    if (c === '"') {
      if (quoted) { quoted = false; closed = true }
      else if (closed) { field += '"'; closed = false; quoted = true }
      else if (!field) quoted = true
      else throw new Error('Unexpected quote in CSV field.')
    } else if (!quoted && c === ',') finishField()
    else if (!quoted && c === '\n') {
      finishField()
      if (row.some(Boolean)) rows.push(row)
      row = []
    } else {
      if (closed && c.trim()) throw new Error('Expected a comma after a quoted CSV field.')
      if (!closed) field += c
    }
  }
  if (quoted) throw new Error('An opening quote in the CSV is missing its closing quote.')
  finishField()
  if (row.some(Boolean)) rows.push(row)
  return rows
}

export function importTrajectoryCsv(text: string) {
  const [headers, ...rows] = records(text)
  if (!headers || !rows.length) throw new Error('Include a header row and at least one particle state.')
  const missing = required.filter(key => !headers.includes(key))
  if (missing.length) throw new Error('Missing CSV columns: ' + missing.join(', '))
  if (new Set(headers).size !== headers.length) throw new Error('CSV column names must be unique.')
  let frames = 0
  const trajectories: Design[] = rows.map((values, i) => {
    if (values.length !== headers.length) throw new Error('Different number of fields in CSV record ' + (i + 2) + '.')
    const state: Design = {}
    headers.forEach((key, j) => {
      if (!required.includes(key) && !optional.includes(key)) return
      const value = values[j]
      if (!value && optional.includes(key)) return
      if (!value || ((key !== 'material' && key !== 'shape') && !Number.isFinite(Number(value)))) {
        throw new Error('Invalid ' + key + ' in CSV record ' + (i + 2) + '.')
      }
      state[key] = key === 'material' || key === 'shape' ? value : Number(value)
    })
    if (!Number.isSafeInteger(state.frame) || Number(state.frame) < 0 || !Number.isSafeInteger(state.track_id) || Number(state.track_id) < 0) {
      throw new Error('Frame and track_id must be exactly representable non-negative integers in CSV record ' + (i + 2) + '.')
    }
    frames = Math.max(frames, Number(state.frame) + 1)
    return state
  })
  return { trajectories, frames }
}
