import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'

test('search the live catalog, clear a miss, and open a generator on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  const search = page.getByRole('searchbox', { name: 'Search generators' })
  await search.fill('nuclei')
  await expect(page.getByRole('link', { name: 'Open Cell Painting plate' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Open Particle plate' })).toHaveCount(0)
  await search.fill('nonexistent-generator')
  await expect(page.getByRole('heading', { name: 'No matching generators' })).toBeVisible()
  await page.getByRole('button', { name: 'Show all generators' }).click()
  await page.getByRole('link', { name: 'Open Particle plate' }).click()
  await expect(page.getByLabel('Large-condition diameter (px)')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Generate dataset' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.goBack()
  await expect(page.getByRole('heading', { name: 'Generator catalog' })).toBeVisible()
})

for (const particle of [true, false]) {
  const name = particle ? 'particle_plate' : 'cell_plate'
  const title = particle ? 'Particle plate' : 'Cell Painting plate'
  test(`edit, preview, generate, download and check a ${name} dataset`, async ({ page }) => {
    await page.goto('/')
    await page.getByRole('link', { name: `Open ${title}` }).click()
    await expect(page.getByLabel('Starter preset')).toHaveValue(name + '/small')
    const numericField = page.getByLabel(particle ? 'Large-condition diameter (px)' : 'Mean nucleus diameter (px)')
    await numericField.fill('24')

    // Reduce the fixture plate while preserving a real preset distribution and label writer.
    await page.getByText('Edit full design JSON', { exact: true }).click()
    const editor = page.getByRole('textbox', { name: 'Full design JSON' })
    const design = JSON.parse(await editor.inputValue())
    expect(particle ? design.conditions.large.diameter.mean : design.base_cell.nucleus.diameter.mean).toBe(24)
    design.plate.sites_per_well = 1
    if (particle) {
      design.plate.format = { rows: 2, cols: 4 }
      design.layout = { kind: 'by_row', order: ['control', 'large'] }
      design.expectations = { reference: 'control', differs: { large: ['diameter'] } }
    } else {
      design.plate.format = { rows: 2, cols: 2 }
      design.compounds = { DMSO: design.compounds.DMSO }
      design.layout = { fixed: { A01: 'DMSO', A02: 'DMSO', B01: 'DMSO' }, blanks: 1 }
      delete design.qc_defects
      delete design.expectations
    }
    await editor.fill('{')
    await expect(page.getByRole('button', { name: 'Generate dataset' })).toBeDisabled()
    await editor.fill(JSON.stringify(design))
    await page.getByLabel('Output format').selectOption('tiff')
    await page.getByRole('button', { name: 'Validate design' }).click()
    await expect(page.getByText('Design valid', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Render preview' }).click()
    const preview = page.getByRole('img', { name: 'Generated preview', exact: false })
    await expect(preview).toBeVisible()
    expect(await preview.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBeGreaterThan(0)
    await page.getByText('Generation workflow', { exact: true }).click()
    await expect(page.locator('.react-flow__node')).toHaveCount(3)
    await page.getByRole('button', { name: 'Generate dataset' }).click()
    await expect(page.getByRole('heading', { name: 'Generated files' })).toBeVisible()
    const download = page.waitForEvent('download')
    await page.getByRole('link', { name: 'manifest.json' }).click()
    const manifest = JSON.parse(await readFile((await (await download).path())!, 'utf8'))
    expect(manifest.generator).toBe(name)
    await page.getByLabel('Filter files').fill(particle ? '_mask.tif' : '_nuclei.tif')
    await expect(page.getByRole('link', { name: particle ? /_mask\.tif/ : /_nuclei\.tif/ }).first()).toBeVisible()
    await page.getByRole('button', { name: 'Check dataset' }).click()
    await expect(page.getByText('Recoverability check passed', { exact: true })).toBeVisible()
  })
}
