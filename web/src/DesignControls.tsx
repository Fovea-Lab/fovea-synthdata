import type { Design, EditorField, GeneratorDetail } from './api'

type Schema = {
  $ref?: string
  $defs?: Record<string, Schema>
  properties?: Record<string, Schema>
  additionalProperties?: Schema | boolean
  discriminator?: { propertyName: string }
  anyOf?: Schema[]
  oneOf?: Schema[]
  type?: string
  title?: string
  default?: unknown
  const?: unknown
  enum?: unknown[]
  minimum?: number
  maximum?: number
  multipleOf?: number
}

type EditorProps = {
  design: Design
  generator: GeneratorDetail
  onEdit: (design: Design) => void
}

function isObject(value: unknown): value is Design {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

export function parseDraft(raw: string): { design: Design | null; error: string | null } {
  try {
    const parsed: unknown = JSON.parse(raw)
    return isObject(parsed)
      ? { design: parsed, error: null }
      : { design: null, error: 'Enter a JSON object for this generator.' }
  } catch (error) {
    return { design: null, error: error instanceof Error ? error.message : 'Invalid JSON.' }
  }
}

function dereference(schema: Schema, root: Schema): Schema {
  if (!schema.$ref?.startsWith('#/$defs/')) return schema
  return { ...root.$defs?.[schema.$ref.slice('#/$defs/'.length)], ...schema }
}

// Pydantic publishes nullable fields as anyOf and distribution types as tagged oneOf variants.
function concreteSchema(raw: Schema, root: Schema, value: unknown): Schema {
  const schema = dereference(raw, root)
  const branches = (schema.anyOf ?? schema.oneOf)?.map(branch => dereference(branch, root))
  if (!branches) return schema
  const variants = branches.filter(branch => branch.type !== 'null')
  let variant = variants.length === 1 ? variants[0] : undefined
  const tag = schema.discriminator?.propertyName
  if (tag && isObject(value)) {
    variant = variants.find(branch => branch.properties?.[tag]?.const === value[tag])
  } else if (!variant && value != null) {
    const type = typeof value
    variant = variants.find(branch => branch.type === type || (branch.type === 'integer' && type === 'number'))
  }
  return variant ? { ...schema, ...concreteSchema(variant, root, value) } : schema
}

function fieldAt(design: Design, root: Schema, path: string) {
  let value: unknown = design
  let schema = concreteSchema(root, root, design)
  const keys = path.split('.')
  const parents: Design[] = []
  for (const [index, key] of keys.entries()) {
    if (value !== undefined && !isObject(value)) return null
    const parent = isObject(value) ? value : {}
    parents.push(parent)
    const present = Object.hasOwn(parent, key)
    const property = schema.properties?.[key]
    // A named condition or distribution parameter may be absent from this particular design.
    if (!present && !property) return null
    value = present ? parent[key] : undefined
    const child = property ?? (typeof schema.additionalProperties === 'object' ? schema.additionalProperties : {})
    schema = concreteSchema(child, root, value)
    // An optional nested object can have its own schema-defined default.
    if (value === undefined && index < keys.length - 1) value = schema.default
  }
  function update(next: unknown): Design {
    let index = keys.length - 1
    let result = { ...parents[index], [keys[index]]: next }
    while (--index >= 0) result = { ...parents[index], [keys[index]]: result }
    return result
  }
  return { schema, value: value === undefined ? schema.default : value, update }
}

function controlFor(field: EditorField, schema: Schema, value: unknown, change: (value: unknown) => void) {
  const options = schema.enum
  const widget = field.widget ?? (options ? 'select' : schema.type ?? typeof value)
  if (widget === 'select' && options) {
    // Index DOM options to retain native JSON types for numeric and boolean enums.
    const selected = options.indexOf(value)
    return <select value={selected < 0 ? '' : selected} onChange={event => change(options[Number(event.target.value)])}>
      {selected < 0 && <option value="" disabled>Select a value</option>}
      {options.map((option, index) => <option key={index} value={index}>{String(option)}</option>)}
    </select>
  }
  if (widget === 'checkbox' || widget === 'boolean') {
    return <input type="checkbox" checked={value === true} onChange={event => change(event.target.checked)} />
  }
  if (widget === 'integer' || widget === 'number') {
    return <input type="number" min={schema.minimum} max={schema.maximum}
      step={schema.multipleOf ?? (schema.type === 'integer' ? 1 : 'any')} value={typeof value === 'number' ? value : ''}
      onChange={event => change(Number.isFinite(event.target.valueAsNumber) ? event.target.valueAsNumber : null)} />
  }
  if (widget === 'string' || widget === 'text') {
    return <input type="text" value={typeof value === 'string' ? value : ''} onChange={event => change(event.target.value)} />
  }
  return null
}

export default function DesignControls({ design, generator, onEdit }: EditorProps) {
  const quick = generator.quick_settings ?? []
  const groups = generator.editor?.groups.length
    ? generator.editor.groups
    : [{ title: 'Parameters', fields: quick }]
  return <div className="studio-groups">{groups.map(({ title, fields }, index) => {
    const controls = fields.map(field => {
      const setting = fieldAt(design, generator.settings_schema, field.path)
      if (!setting) return null
      const control = controlFor(field, setting.schema, setting.value, value => onEdit(setting.update(value)))
      if (!control) return null
      const label = field.label ?? setting.schema.title ?? field.path.split('.').at(-1)?.replaceAll('_', ' ')
      return <label key={field.path} className="studio-property"><span>{label}</span>{control}</label>
    }).filter(Boolean)
    if (!controls.length) return null
    return <details key={title} className="studio-group" open={index === 0}>
      <summary>{title}</summary>
      <div className="studio-properties">{controls}</div>
    </details>
  })}</div>
}
