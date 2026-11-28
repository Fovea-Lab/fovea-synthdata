import { expect, test } from '@playwright/test'

test('render an unfamiliar editor definition and round-trip its design JSON', async ({ page }) => {
  const name = 'camera_fixture'
  await page.route('**/generators/' + name, route => route.fulfill({ json: {
    name, title: 'Camera fixture', description: '', tags: [], thumbnail: null,
    capabilities: ['validate'], writers: [], default_writer: '', presets: [], quick_settings: [],
    editor: { groups: [
      { title: 'Camera', fields: [
        { path: 'camera.gain', label: 'Gain' }, { path: 'camera.active', label: 'Enabled' },
        { path: 'camera.bits', label: 'Bit depth' }, { path: 'label', label: 'Sample name' },
      ] },
      { title: 'Acquisition', fields: [{ path: 'frames', label: 'Frames' }] },
    ] },
    settings_schema: {
      properties: {
        camera: { $ref: '#/$defs/Camera', default: { gain: 2, bits: 16, active: true, serial: 'preset' } },
        label: { anyOf: [{ type: 'string' }, { type: 'null' }], default: null },
        frames: { type: 'integer', default: 3 },
      },
      $defs: { Camera: { properties: {
        gain: { type: 'number', minimum: 0 }, active: { type: 'boolean' }, bits: { enum: [8, 16], type: 'integer' },
      } } },
    },
  } }))
  await page.goto('/#/generators/' + name)
  await expect(page.getByLabel('Gain')).toHaveValue('2')
  await expect(page.getByLabel('Enabled')).toBeChecked()
  await expect(page.getByLabel('Frames')).toBeHidden()
  await page.getByLabel('Gain').fill('3.5')
  await page.getByLabel('Enabled').uncheck()
  await page.getByLabel('Bit depth').selectOption({ label: '8' })
  await page.getByLabel('Sample name').fill('A01')
  await page.getByText('Acquisition', { exact: true }).click()
  await page.getByLabel('Frames').fill('9')
  await page.getByRole('button', { name: 'Edit full design JSON' }).click()
  const editor = page.getByLabel('Full design JSON')
  const design = JSON.parse(await editor.inputValue())
  expect(design).toEqual({
    generator: name, camera: { gain: 3.5, bits: 8, active: false, serial: 'preset' }, label: 'A01', frames: 9,
  })

  const upload = page.getByLabel('Import design JSON', { exact: true })
  await upload.setInputFiles({ name: 'wrong.json', mimeType: 'application/json', buffer: Buffer.from('{"generator":"other"}') })
  await expect(page.getByRole('alert')).toContainText(name)
  expect(JSON.parse(await editor.inputValue())).toEqual(design)
  design.camera.gain = 7
  await upload.setInputFiles({ name: 'camera.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(design)) })
  await expect(editor).toHaveValue(JSON.stringify(design))
  await page.getByRole('button', { name: 'Controls', exact: true }).click()
  await expect(page.getByLabel('Gain')).toHaveValue('7')
})

test('correct an invalid hologram population after importing the JSON', async ({ page }) => {
  await page.goto('/#/generators/hologram')
  await page.getByLabel('Import design JSON', { exact: true }).setInputFiles({
    name: 'populations.json', mimeType: 'application/json', buffer: Buffer.from('{"generator":"hologram","populations":[null]}'),
  })
  await page.getByText('Particles and trajectories', { exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Population 1 must be an object')
  await page.getByRole('button', { name: 'Edit full design JSON' }).click()
  await page.getByLabel('Full design JSON').fill('{"generator":"hologram","populations":[]}')
  await page.getByRole('button', { name: 'Controls', exact: true }).click()
  await page.getByText('Particles and trajectories', { exact: true }).click()
  await expect(page.getByRole('button', { name: 'Add population' })).toBeVisible()
})
