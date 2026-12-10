import { expect, test } from '@playwright/test'

test('combine catalog filters and retain them on return, refresh and a mobile deep link', async ({ page }) => {
  await page.goto('/')
  const catalogSize = (await (await page.request.get('/catalog')).json()).length
  await page.getByRole('button', { name: 'Trajectory analysis' }).click()
  await expect(page.locator('.catalog-card')).toHaveCount(3)
  await page.getByLabel('Topic', { exact: true }).selectOption('Particles')
  await expect(page.locator('.catalog-card')).toHaveCount(2)
  await page.getByLabel('Sort by').selectOption('title-desc')
  await expect(page.locator('.catalog-card').first()).toHaveAccessibleName('Open Particle tracking')
  await page.getByRole('searchbox', { name: 'Search generators' }).fill('trajectory analysis')
  await expect(page.locator('.catalog-card')).toHaveCount(2)
  const filteredURL = page.url()
  await page.getByRole('link', { name: 'Open Holographic microscopy' }).click()
  await expect(page.getByRole('heading', { name: 'Holographic microscopy', exact: true })).toBeVisible()
  await page.goBack()
  await expect(page).toHaveURL(filteredURL)
  await page.reload()
  await expect(page.getByRole('button', { name: 'Trajectory analysis' })).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByLabel('Topic', { exact: true })).toHaveValue('Particles')
  await page.setViewportSize({ width: 340, height: 780 })
  const deepLink = new URL(filteredURL)
  deepLink.searchParams.set('application', 'trajectory analysis')
  deepLink.searchParams.set('tag', ' PARTICLES ')
  await page.goto(deepLink.toString())
  await expect(page.getByLabel('Application', { exact: true })).toHaveValue('Trajectory analysis')
  await expect(page.getByLabel('Topic', { exact: true })).toHaveValue('Particles')
  await expect(page.getByLabel('Sort by')).toHaveValue('title-desc')
  await expect(page.locator('.catalog-card').first()).toHaveAccessibleName('Open Particle tracking')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expect(page.locator('.catalog-card')).toHaveCount(catalogSize)
  await expect(page.getByLabel('Application', { exact: true })).toHaveValue('')
})

test('discover an added generator from application and topic metadata', async ({ page }) => {
  const catalogSize = (await (await page.request.get('/catalog')).json()).length
  await page.route('**/catalog', async route => {
    const response = await route.fetch()
    const generators = await response.json()
    await route.fulfill({ json: [...generators, {
      name: 'new_specimen', title: 'New specimen', description: 'Estimate particle diameters.',
      tags: ['Sizing'], applications: ['Size estimation'], thumbnail: null,
    }] })
  })
  await page.goto('/')
  await page.getByRole('button', { name: 'Size estimation' }).click()
  await page.getByLabel('Topic', { exact: true }).selectOption('Sizing')
  await page.getByLabel('Sort by').selectOption('application')
  await expect(page.locator('.catalog-card')).toHaveCount(1)
  await expect(page.getByRole('link', { name: 'Open New specimen' })).toHaveAttribute('href', '#/generators/new_specimen')
  await page.getByRole('searchbox').fill('missing')
  await expect(page.getByRole('heading', { name: 'No matching generators' })).toBeVisible()
  await page.getByRole('button', { name: 'Show all generators' }).click()
  await expect(page.locator('.catalog-card')).toHaveCount(catalogSize + 1)
})
