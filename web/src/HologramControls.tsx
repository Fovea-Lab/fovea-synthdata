import { useEffect, useRef, useState } from 'react'
import type { Design } from './api'
import { importTrajectoryCsv } from './trajectoryCsv'

type Schema = { default?: unknown; properties?: Record<string, Schema>; $defs?: Record<string, Schema> }
type Field = [key: string, label: string, unitStep?: number | 'any']
type Pair = [string, string]
type Edit = (next: Design) => void

const protocol: Field[] = [['frames', 'Frames', 1], ['fps', 'Frame rate (Hz)'], ['width_px', 'Image width (px)', 1], ['height_px', 'Image height (px)', 1]]
const chamber: Field[] = [['depth_um', 'Chamber depth (µm)'], ['focus_z_um', 'Focus position z (µm)']]
const medium: Field[] = [['wavelength_um', 'Vacuum wavelength (µm)'], ['medium_index', 'Medium refractive index']]
const camera: Field[] = [['blank_electrons', 'Blank signal (electrons)'], ['gain_adu_per_electron', 'Gain (ADU/electron)'], ['offset_adu', 'Camera offset (ADU)'], ['read_noise_electrons', 'Read noise (electrons RMS)']]
const flow: Field[] = [['temperature_k', 'Temperature (K)'], ['viscosity_mpa_s', 'Viscosity (mPa·s)'], ['flow_x_um_s', 'Flow x (µm/s)'], ['flow_y_um_s', 'Flow y (µm/s)'], ['flow_z_um_s', 'Flow z (µm/s)']]
const opticalPopulation: Field[] = [['diameter_min_um', 'Minimum diameter (µm)'], ['diameter_max_um', 'Maximum diameter (µm)'], ['index_min', 'Minimum refractive index'], ['index_max', 'Maximum refractive index']]
const drag: Field[] = [['hydrodynamic_ratio', 'Drag radius / optical radius'], ['density_contrast_kg_m3', 'Excess density (kg/m³)']]
const rotation: Field[] = [['initial_angle_deg', 'Initial angle (°)'], ['rotation_deg_s', 'Angular speed (°/s)']]
const sampling: Pair[] = [['field_of_view', 'Field of view'], ['pixel_size', 'Object-space pixel size'], ['magnification', 'Camera pitch and magnification']]
const cols = 'frame,track_id,material,x_um,y_um,z_um,diameter_um,refractive_index,shape,angle_deg'
const blankPopulation = { material: 'colloid', count: 1, shape: 'sphere', diameter_min_um: 1, diameter_max_um: 2, index_min: 1.38, index_max: 1.4 }

function valueOf(d: Design, s: Schema | undefined, k: string) {
  return Object.hasOwn(d, k) ? d[k] : s?.properties?.[k]?.default
}

function Numbers({ data, schema, fields, onEdit }: { data: Design; schema?: Schema; fields: Field[]; onEdit: Edit }) {
  return fields.map(([key, label, step]) => {
    const value = valueOf(data, schema, key)
    return <label key={key}>{label}
      <input type="number" step={step ?? 'any'} value={typeof value === 'number' ? value : ''}
        onChange={event => onEdit({ ...data, [key]: Number.isFinite(event.target.valueAsNumber) ? event.target.valueAsNumber : null })} />
    </label>
  })
}

function Choice({ label, value, options, onChange }: { label: string; value: unknown; options: Pair[]; onChange: (value: string) => void }) {
  return <label>{label}<select value={typeof value === 'string' ? value : ''} onChange={e => onChange(e.target.value)}>
    {options.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
  </select></label>
}

function Check({ label, checked, onChange }: { label: string; checked: unknown; onChange: (checked: boolean) => void }) {
  return <label className="holo-check"><input type="checkbox" checked={checked === true} onChange={e => onChange(e.target.checked)} />{label}</label>
}

function Population({ data, schema, onEdit, onRemove, number }: { data: Design; schema?: Schema; onEdit: Edit; onRemove: () => void; number: number }) {
  const shape = valueOf(data, schema, 'shape')
  return <fieldset className="holo-population">
    <legend>Population {number}</legend>
    <div className="studio-fields">
      <label>Material<input value={typeof data.material === 'string' ? data.material : ''} onChange={e => onEdit({ ...data, material: e.target.value })} /></label>
      <Numbers data={data} schema={schema} fields={[[ 'count', 'Particle count', 1 ]]} onEdit={onEdit} />
      <Choice label="Shape" value={shape} options={[[ 'sphere', 'Sphere' ], [ 'dimer', 'Two-lobe dimer' ]]} onChange={shape => onEdit({ ...data, shape })} />
    </div>
    <details><summary>Size, refractive index and drag</summary><div className="studio-fields">
      <Numbers data={data} schema={schema} fields={[...opticalPopulation, ...drag, ...(shape === 'dimer' ? rotation : [])]} onEdit={onEdit} />
    </div></details>
    <button className="studio-text-button" type="button" onClick={onRemove} aria-label={'Remove population ' + number}>Remove population</button>
  </fieldset>
}

export default function HologramControls({ design, schema, onEdit }: { design: Design; schema: Schema; onEdit: Edit }) {
  const [csvError, setCsvError] = useState('')
  const previousPopulations = useRef<Design[]>([])
  const fileRequest = useRef(0)
  const currentDraft = useRef(design)
  useEffect(() => { currentDraft.current = design }, [design])
  useEffect(() => () => { fileRequest.current++ }, [])
  const listed = valueOf(design, schema, 'populations')
  const populations: unknown[] = Array.isArray(listed) ? listed : []
  const imported = Array.isArray(design.trajectories) && design.trajectories.length > 0
  const popSchema = Object.values(schema.$defs ?? {}).find(def => def.properties?.hydrodynamic_ratio)
  const get = (key: string) => valueOf(design, schema, key)
  const mode = get('sampling')
  const num = (fields: Field[]) => <Numbers data={design} schema={schema} fields={fields} onEdit={onEdit} />
  const set = (key: string, value: unknown) => onEdit({ ...design, [key]: value })
  const number = (key: string) => {
    const value = get(key)
    return typeof value === 'number' ? value : NaN
  }
  const pitch = mode === 'field_of_view' ? number('field_width_um') / number('width_px')
    : mode === 'magnification' ? number('sensor_pixel_um') / number('magnification') : number('pixel_size_um')
  const duration = number('frames') / number('fps')
  const width = pitch * number('width_px'), height = pitch * number('height_px')
  const fmt = (n: number) => String(Number(n.toPrecision(5)))

  async function importCsv(file: File) {
    const token = ++fileRequest.current
    try {
      const text = await file.text()
      if (fileRequest.current !== token) return
      const result = importTrajectoryCsv(text)
      // Keep camera edits made while the file was being read.
      const latest = currentDraft.current
      const source = valueOf(latest, schema, 'populations')
      if (Array.isArray(source) && source.length) previousPopulations.current = source
      onEdit({ ...latest, ...result, populations: [] })
      setCsvError('')
    } catch (reason) {
      if (fileRequest.current === token) setCsvError(reason instanceof Error ? reason.message : 'Unable to read this CSV.')
    }
  }

  return <div className="hologram-controls">
    <div className="studio-fields">{num(protocol)}</div>
    <p className="holo-dimensions">{Number.isFinite(width) && Number.isFinite(height) && width > 0 && height > 0 ? fmt(width) + ' × ' + fmt(height) + ' µm field' : ''}{Number.isFinite(duration) && duration > 0 ? ' · ' + fmt(duration) + ' s acquisition' : ''}</p>
    <details className="studio-details holo-group"><summary>Particles and trajectories</summary>
      {imported ? <div className="holo-imported">
        <p>{(design.trajectories as unknown[]).length} supplied particle states</p>
        <button type="button" className="studio-btn" onClick={() => {
          const { trajectories, ...rest } = design
          onEdit({ ...rest, populations: previousPopulations.current.length ? previousPopulations.current : [{ ...blankPopulation }] })
          setCsvError('')
        }}>Use simulated populations</button>
      </div> : <>
        {populations.map((pop, i) => pop && typeof pop === 'object' && !Array.isArray(pop) ? <Population key={i} number={i + 1} data={pop as Design} schema={popSchema}
          onEdit={updated => set('populations', populations.map((p, j) => j === i ? updated : p))}
          onRemove={() => set('populations', populations.filter((_, j) => j !== i))} />
          : <p role="alert" className="studio-notice" key={i}>Population {i + 1} must be an object. Open the design JSON to correct it.</p>)}
        <button type="button" className="studio-btn" onClick={() => set('populations', [...populations, { ...blankPopulation, material: 'colloid-' + (populations.length + 1) }])}>Add population</button>
        <div className="studio-fields"><Choice label="Motion" value={get('motion')} options={[[ 'brownian', 'Brownian motion with drift' ], [ 'static', 'Static' ]]} onChange={v => set('motion', v)} />
          {num([['seed', 'Random seed', 1]])}</div>
        <Check label="Match optical diameter draws across populations" checked={get('match_diameters')} onChange={v => set('match_diameters', v)} />
        {get('motion') === 'brownian' && <details><summary>Fluid and flow</summary><div className="studio-fields">{num(flow)}</div></details>}
      </>}
      {imported && <div className="studio-fields">{num([['seed', 'Random seed', 1]])}</div>}
      <details><summary>Import trajectory CSV</summary>
        <p className="holo-help">Use zero-based frames, integer track IDs, and particle centers in micrometers. Importing sets the frame count and replaces the simulated populations.</p>
        <a className="studio-schema" download="trajectory-example.csv" href={'data:text/csv;charset=utf-8,' + encodeURIComponent(cols + '\n0,1,oil,2,2,2,1.5,1.41,sphere,0\n1,1,oil,2.1,2,2,1.5,1.41,sphere,0\n')}>Download example CSV</a>
        <label>Trajectory CSV<input type="file" accept=".csv,text/csv" onChange={e => {
          const file = e.target.files?.[0]
          e.target.value = ''
          if (file) void importCsv(file)
        }} /></label>
        {csvError && <p role="alert" className="studio-notice">{csvError}</p>}
      </details>
    </details>
    <details className="studio-details holo-group"><summary>Optics and camera</summary>
      <div className="studio-fields">
        <Choice label="Spatial calibration" value={mode} options={sampling} onChange={v => set('sampling', v)} />
        {mode === 'field_of_view' ? num([['field_width_um', 'Field width (µm)']]) : mode === 'magnification' ? num([['sensor_pixel_um', 'Camera pixel pitch (µm)'], ['magnification', 'Magnification (×)']]) : num([['pixel_size_um', 'Object-space pixel pitch (µm)']])}
        {num([...chamber, ...medium, ...camera])}
      </div>
      <Check label="Simulate photon shot noise" checked={get('shot_noise')} onChange={v => set('shot_noise', v)} />
    </details>
  </div>
}
