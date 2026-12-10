import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'

interface GalleryIndex {
  catalog: { name: string; title: string }[]
  demos: Record<string, { preview: { kind: 'tour' | 'still' | 'movie' }; writer: string }>
  build: { package: string; version: string; release: boolean }
}

async function snapshot(page: Page): Promise<GalleryIndex> {
  const response = await page.request.get('demos/index.json')
  expect(response.ok()).toBeTruthy()
  return response.json()
}

async function expectImage(page: Page) {
  const image = page.getByRole('region', { name: 'Generator preview' }).getByRole('img')
  await expect(image).toBeVisible()
  await expect.poll(() => image.evaluate((node: HTMLImageElement) => node.complete && node.naturalWidth > 0)).toBe(true)
  return image
}

async function checkAccessibility(page: Page) {
  const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  expect(result.violations.map(({ id, nodes }) => ({ id, targets: nodes.map(node => node.target) }))).toEqual([])
}

test('keyboard journey, share link and checksum downloads', async ({ page, context, baseURL }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  await page.goto('./')
  await expect(page.getByRole('heading', { name: 'Generator catalog' })).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('main')).toBeFocused()
  await page.getByRole('searchbox').fill('particle plate')
  const generator = page.getByRole('link').filter({ has: page.getByRole('heading', { name: 'Particle plate', exact: true }) })
  await generator.focus()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/#\/generators\/particle_plate$/)
  await expect(page.getByRole('main')).toBeFocused()
  const tour = page.getByRole('button', { name: 'B01 · Larger particles' })
  await tour.focus()
  await page.keyboard.press('Space')
  await expect(tour).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByText('mean diameter of 24 px')).toBeVisible()
  await page.getByRole('button', { name: 'Copy link' }).click()
  await expect(page.getByText('Link copied')).toBeVisible()
  const link = await page.evaluate(() => navigator.clipboard.readText())
  expect(link).toBe(`${baseURL}#/generators/particle_plate`)
  await page.goto(link)

  const downloads = new Map<string, Buffer>()
  for (const label of [/Download dataset ZIP/, 'Download design JSON', 'Download manifest', 'Download SHA-256 checksums']) {
    const event = page.waitForEvent('download')
    await page.getByRole('link', { name: label }).click()
    const download = await event
    downloads.set(download.suggestedFilename(), await readFile(await download.path()))
  }
  const sums = downloads.get('SHA256SUMS')?.toString().trim().split('\n')
  expect(sums).toHaveLength(3)
  for (const line of sums ?? []) {
    const [digest, path] = line.split('  ')
    expect(createHash('sha256').update(downloads.get(path)!).digest('hex')).toBe(digest)
  }
  await page.getByText('Use the Python SDK', { exact: true }).click()
  await expect(page.getByText(/sdk.generate/)).toBeVisible()
  await checkAccessibility(page)
})

test('registry entries render on mobile with motion under visitor control', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const data = await snapshot(page)
  expect(data.catalog.map(entry => entry.name)).toEqual(expect.arrayContaining([
    'cell_lineage', 'cell_plate', 'confocal_beads', 'confocal_cell', 'hologram', 'particle_plate', 'particle_tracking',
  ]))
  const apiRequests: string[] = []
  page.on('request', request => {
    const { pathname } = new URL(request.url())
    if (/\/(catalog|generators|runs|preview|validate)(\/|$)/.test(pathname)) apiRequests.push(pathname)
  })
  await page.goto('./')
  await expect(page.getByRole('heading', { name: 'Generator catalog' })).toBeVisible()
  await checkAccessibility(page)

  for (const { name, title } of data.catalog) {
    await page.goto(`./#/generators/${name}`)
    await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
    const image = await expectImage(page)
    if (data.demos[name].preview.kind === 'movie') {
      await expect(image).toHaveAttribute('src', /poster\.png$/)
      await page.getByRole('button', { name: 'Play preview' }).click()
      await expect(image).toHaveAttribute('src', /preview\.gif$/)
      await expectImage(page)
      await page.getByRole('button', { name: 'Stop preview' }).click()
      await expect(image).toHaveAttribute('src', /poster\.png$/)
    } else if (data.demos[name].preview.kind === 'tour') {
      await page.getByRole('group', { name: 'Select preview view' }).getByRole('button').last().click()
      await expect(image).toHaveAttribute('src', /field-2\.png$/)
      await expectImage(page)
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await checkAccessibility(page)
  }
  await page.goto('./#/generators/cell_lineage')
  await expect(page.getByRole('link', { name: 'CellSium', exact: true })).toBeVisible()
  await expect(page.getByText('Upstream project used as inspiration')).toBeVisible()
  await page.goto('./#/generators/hologram')
  await expect(page.getByRole('link', { name: /pylorenzmie 3.4.0/ })).toBeVisible()
  await expect(page.getByText('Code invoked by the renderer')).toBeVisible()
  expect(apiRequests).toEqual([])

  await page.getByRole('link', { name: 'Install', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Install SynthData' })).toBeVisible()
  await expect(page.getByText(/Mehdi Molaei/)).toBeVisible()
  const localApp = page.locator('pre').filter({ hasText: 'synthdata-api --host 127.0.0.1' })
  const { package: packageName, release, version } = data.build
  if (release) {
    await expect(localApp).toContainText(packageName + '[')
    await expect(localApp).toContainText(']==' + version)
    await expect(localApp).not.toContainText('pnpm')
    await expect(page.getByRole('link', { name: 'View the PyPI release' }))
      .toHaveAttribute('href', `https://pypi.org/project/${packageName}/${version}/`)
  } else {
    await expect(localApp).toContainText("install '.[")
  }
  for (const { title } of data.catalog) {
    await expect(page.getByRole('link', { name: title, exact: true })).toBeVisible()
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await checkAccessibility(page)
})
