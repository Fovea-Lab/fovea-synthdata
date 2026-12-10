import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'

test('save a design separately, then pause, resume and cancel Cell Painting', async ({ page }) => {
  const submissions: string[] = []
  page.on('request', request => {
    if (request.method() === 'POST' && new URL(request.url()).pathname === '/runs') submissions.push(request.url())
  })
  await page.goto('/#/generators/cell_plate')
  await page.getByText('Image acquisition', { exact: true }).click()
  await page.getByLabel('Random seed').fill('37')
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Save design', exact: true }).click()
  const saved = await download
  expect(JSON.parse(await readFile((await saved.path())!, 'utf8'))).toMatchObject({ generator: 'cell_plate', seed: 37 })
  expect(submissions).toHaveLength(0)

  const submitted = page.waitForResponse(response => response.request().method() === 'POST' && new URL(response.url()).pathname === '/runs')
  const generate = page.getByRole('button', { name: 'Generate dataset', exact: true })
  await generate.click()
  const { id } = await (await submitted).json()
  try {
    const panel = page.getByRole('region', { name: 'Dataset run' })
    const status = panel.getByRole('status')
    await expect(panel.getByRole('progressbar')).toBeVisible()
    await panel.getByRole('button', { name: 'Pause', exact: true }).click()
    await expect(status).toHaveText('paused')
    await expect(generate).toBeDisabled()
    await page.reload()
    await expect(status).toHaveText('paused')
    await panel.getByRole('button', { name: 'Resume', exact: true }).click()
    await expect(status).toHaveText('running')
    await panel.getByRole('button', { name: 'Cancel', exact: true }).click()
    await panel.getByRole('button', { name: 'Confirm cancel', exact: true }).click()
    await expect(status).toHaveText('cancelled')
    await expect(generate).toBeEnabled()
    expect(submissions).toHaveLength(1)
  } finally {
    await page.request.post('/runs/' + id + '/cancel')
  }
})
