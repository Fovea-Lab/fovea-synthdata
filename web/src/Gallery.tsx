import { useEffect, useState, type ReactNode } from 'react'
import type { GeneratorSummary } from './api'
import Catalog from './Catalog'
import { siteAsset } from './siteAsset'
import './gallery.css'

interface TourStep {
  label: string
  image: string
  description: string
}

type Preview =
  | { kind: 'tour'; caption: string; steps: TourStep[] }
  | { kind: 'movie'; caption: string; poster: string; animation: string; wide: boolean }
  | { kind: 'still'; caption: string; image: string; alt: string; wide: boolean }

interface Reference {
  kind: string
  label: string
  url: string
}

interface Demo {
  preview: Preview
  archive: string
  archiveBytes: number
  design: string
  seed: number
  writer: string
  writers: string[]
  truth: string[]
  canCheck: boolean
  references: Reference[]
}

interface Build {
  authors: string[]
  package: string
  revision: string
  version: string
  repository: string
  release: boolean
  dirty: boolean
}

interface GalleryData {
  catalog: GeneratorSummary[]
  demos: Record<string, Demo>
  fullExtras: string[]
  build: Build
}

async function loadGallery(signal: AbortSignal): Promise<GalleryData> {
  const response = await fetch(siteAsset('demos/index.json'), { signal })
  if (!response.ok) throw new Error('The gallery examples could not be loaded.')
  return response.json()
}

function demoAsset(name: string, file: string) {
  return siteAsset(`demos/${name}/${file}`)
}

function PreviewPanel({ preview, generator }: { preview: Preview; generator: GeneratorSummary }) {
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  if (preview.kind === 'tour') {
    const step = preview.steps[index]
    return <figure className="gallery-preview">
      <div className="gallery-preview__stage">
        <img src={demoAsset(generator.name, step.image)} alt={`Simulated microscopy for ${step.label}`} />
      </div>
      <figcaption>
        <div className="gallery-controls" role="group" aria-label="Select preview view">
          {preview.steps.map(({ label }, position) =>
            <button key={label} type="button" aria-pressed={index === position} onClick={() => setIndex(position)}>
              {label}
            </button>)}
        </div>
        <p aria-live="polite">{step.description}</p>
        <p className="gallery-caption">{preview.caption}</p>
      </figcaption>
    </figure>
  }

  const image = preview.kind === 'still' ? preview.image : playing ? preview.animation : preview.poster
  return <figure className="gallery-preview">
    <div className={`gallery-preview__stage${preview.wide ? ' gallery-preview__stage--wide' : ''}`}>
      <img src={demoAsset(generator.name, image)}
        alt={preview.kind === 'still' ? preview.alt : `${generator.title} simulated recording`} />
    </div>
    <figcaption>
      {preview.kind === 'movie' && <div className="gallery-controls">
        <button type="button" onClick={() => setPlaying(active => !active)}>
          {playing ? 'Stop preview' : 'Play preview'}
        </button>
      </div>}
      <p>{preview.caption}</p>
    </figcaption>
  </figure>
}

function Command({ children }: { children: ReactNode }) {
  return <pre className="gallery-command"><code>{children}</code></pre>
}

function installCommand(build: Build, extras: readonly string[]) {
  const selected = extras.join(',')
  const packageSpec = build.release ? `${build.package}[${selected}]==${build.version}` : `.[${selected}]`
  return `python -m pip install '${packageSpec}'`
}

function ShareLink() {
  const [status, setStatus] = useState('')
  async function copy() {
    const link = new URL(window.location.href)
    link.search = ''
    try {
      await navigator.clipboard.writeText(link.href)
      setStatus('Link copied')
    } catch {
      setStatus('Copy the address from your browser.')
    }
  }
  return <div className="gallery-share">
    <button type="button" onClick={copy}>Copy link</button>
    <span role="status">{status}</span>
  </div>
}

function DemoPage({ generator, demo, build }: { generator: GeneratorSummary; demo: Demo; build: Build }) {
  const name = generator.name
  const output = `${name}-data`
  const generate = `synthdata generate ${demo.design} -o ${output} --writer ${demo.writer} --workers 1`
  return <article className="gallery-detail">
    <a className="gallery-back" href="#/">All generators</a>
    <header className="gallery-heading">
      <div>
        <h1>{generator.title}</h1>
        <p>{generator.description}</p>
      </div>
      <ShareLink />
    </header>

    <div className="gallery-experiment">
      <section aria-labelledby="preview-title">
        <h2 id="preview-title">Generator preview</h2>
        <PreviewPanel preview={demo.preview} generator={generator} />
      </section>
      <section className="gallery-download" aria-labelledby="download-title">
        <h2 id="download-title">Example dataset</h2>
        <p>Images, ground truth, the resolved design, and a manifest with file hashes. Extract the ZIP into its own folder.</p>
        <a className="gallery-primary" href={demoAsset(name, demo.archive)} download>
          Download dataset ZIP <span>· {Math.ceil(demo.archiveBytes / 1024).toLocaleString('en')} KiB</span>
        </a>
        <div className="gallery-file-links">
          <a href={demoAsset(name, demo.design)} download>Download design JSON</a>
          <a href={demoAsset(name, 'manifest.json')} download>Download manifest</a>
          <a href={demoAsset(name, 'SHA256SUMS')} download>Download SHA-256 checksums</a>
        </div>
        <dl className="gallery-facts">
          <div><dt>Seed</dt><dd>{demo.seed}</dd></div>
          <div><dt>Example writer</dt><dd>{demo.writer}</dd></div>
          {demo.writers.length > 1 && <div><dt>All writers</dt><dd>{demo.writers.join(', ')}</dd></div>}
        </dl>
        <h3>Ground truth and metadata</h3>
        <ul className="gallery-truth">
          {demo.truth.map(path => <li key={path}><code>{path}</code></li>)}
        </ul>
        <details className="gallery-verify">
          <summary>Verify the downloads</summary>
          <p>Save the ZIP, design JSON, manifest, and checksum file together before running this command.</p>
          <Command>{'shasum -a 256 -c SHA256SUMS'}</Command>
          <p>On Windows, compare the PowerShell <code>Get-FileHash</code> output with the listed hashes.</p>
        </details>
      </section>
    </div>

    <section className="gallery-reproduce" aria-labelledby="reproduce-title">
      <h2 id="reproduce-title">Reproduce it locally</h2>
      <p>Use Python 3.12 or newer in an activated environment. Save the design JSON in your working directory.
        {build.release ? ` Install SynthData ${build.version} to match this example.` : ' Run the install command from the gallery’s source checkout.'}</p>
      <h3>Command line</h3>
      <Command>{`${installCommand(build, [name])}\n${generate}${demo.canCheck ? `\nsynthdata check ${output}` : ''}`}</Command>
      <details>
        <summary>Use the Python SDK</summary>
        <Command>{`import json
from pathlib import Path
from synthdata import sdk

design = json.loads(Path("${demo.design}").read_text(encoding="utf-8"))
manifest = sdk.generate(design, "${name}-sdk-data", writer="${demo.writer}", workers=1)
print(manifest.design_sha256)`}</Command>
      </details>
      <p>Compare <code>design_sha256</code> and the <code>files</code> hashes in the manifests using the same
        source revision and dependency versions.</p>
      <a href="#/install">Install the local app and see source details</a>
    </section>

    {demo.references.length > 0 && <section className="gallery-reproduce" aria-labelledby="references-title">
      <h2 id="references-title">Methods and code attribution</h2>
      <p><a href={`${build.repository}/blob/${build.release ? build.revision : 'main'}/docs/methods.md`}>Simulation assumptions, validation limits and sources</a></p>
      <ul className="gallery-references">
        {demo.references.map(reference => <li key={reference.url}>
          <span>{reference.kind}</span>
          <a href={reference.url}>{reference.label}</a>
        </li>)}
      </ul>
    </section>}
  </article>
}

function InstallPage({ data }: { data: GalleryData }) {
  const { build } = data
  const source = `${build.repository}/tree/${build.revision}`
  const pypi = `https://pypi.org/project/${build.package}/${build.version}/`
  const frontend = build.release ? '' : 'pnpm --dir web install --frozen-lockfile\npnpm --dir web run build\n'
  return <article className="gallery-detail gallery-install">
    <a className="gallery-back" href="#/">All generators</a>
    <header className="gallery-heading">
      <div>
        <h1>Install SynthData</h1>
        <p>Version {build.version} · Python 3.12 or newer</p>
        {build.release
          ? <p>Use the matching wheel for the CLI, SDK, and local browser app. <a href={pypi}>View the PyPI release</a></p>
          : <p>This preview uses the local source checkout{build.dirty ? ' with working-tree changes' : ''}.</p>}
      </div>
    </header>
    <section>
      <h2>Install one generator</h2>
      <p>Create and activate an environment, then run the command for the generator you need.</p>
      <Command>{'python -m venv .venv\nsource .venv/bin/activate'}</Command>
      <p>On Windows, activate with <code>.venv\Scripts\Activate.ps1</code> in PowerShell.</p>
      <dl className="gallery-install-list">
        {data.catalog.map(generator => <div key={generator.name}>
          <dt><a href={`#/generators/${encodeURIComponent(generator.name)}`}>{generator.title}</a></dt>
          <dd><Command>{installCommand(build, [generator.name])}</Command></dd>
        </div>)}
      </dl>
    </section>
    <section>
      <h2>Install all generators and run the local app</h2>
      <p>{build.release
        ? 'The release wheel includes the browser app.'
        : 'From the checkout root, build the browser app with Node.js 22.12 or newer and pnpm 10 before installing.'}</p>
      <Command>{`${frontend}${installCommand(build, data.fullExtras)}\nsynthdata-api --host 127.0.0.1 --port 8000`}</Command>
      <p>Open <a href="http://127.0.0.1:8000/">the local app at 127.0.0.1:8000</a> to import a design JSON and generate a dataset.</p>
    </section>
    <section>
      <h2>Cite SynthData</h2>
      <p>{build.authors.join(', ')}. <cite>Fovea SynthData</cite>, version {build.version}. Fovea Lab.</p>
      <p>Source revision <code className="gallery-revision">{build.revision}</code></p>
      <ul className="gallery-install-links">
        <li><a href={build.release ? source : build.repository}>Source repository</a></li>
        <li><a href={`${build.repository}/blob/${build.release ? build.revision : 'main'}/CITATION.cff`}>Software citation</a></li>
        <li><a href={siteAsset('LICENSE.txt')}>Project license</a></li>
        <li><a href={siteAsset('assets/third-party-licenses.json')}>Browser bundle license notices</a></li>
        <li><a href={siteAsset('SHA256SUMS')} download>Gallery SHA-256 checksums</a></li>
      </ul>
    </section>
  </article>
}

export default function Gallery({ name, install }: { name: string; install: boolean }) {
  const [data, setData] = useState<GalleryData | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const generator = data?.catalog.find(entry => entry.name === name)
  const title = install ? 'Install SynthData' : name ? generator?.title : 'Generator catalog'

  useEffect(() => {
    const controller = new AbortController()
    loadGallery(controller.signal).then(result => {
      if (!controller.signal.aborted) setData(result)
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : String(reason))
    })
    return () => controller.abort()
  }, [attempt])

  useEffect(() => {
    document.title = `${title ?? 'SynthData gallery'} · Fovea Lab`
  }, [title])

  if (error) return <section className="site-message" role="alert">
    <h1>Couldn’t load the gallery</h1>
    <p>{error}</p>
    <button onClick={() => { setError(''); setAttempt(previous => previous + 1) }}>Try again</button>
  </section>
  if (!data) return <p className="site-message" role="status">Loading gallery…</p>
  if (install) return <InstallPage data={data} />
  if (!name) return <Catalog generators={data.catalog} />
  if (!generator || !data.demos[name]) return <section className="site-message">
    <h1>Generator not found</h1><a href="#/">Browse all generators</a>
  </section>
  return <DemoPage key={name} generator={generator} demo={data.demos[name]} build={data.build} />
}
