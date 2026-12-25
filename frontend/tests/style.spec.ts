// Section 9: the look of the page.
import { expect, test } from '@playwright/test'
import { checkSample } from './helpers'

test('uses Inter for all text, bundled with the app', async ({ page }) => {
  const elsewhere: string[] = []
  page.on('request', (request) => {
    if (new URL(request.url()).hostname !== 'localhost') elsewhere.push(request.url())
  })
  await checkSample(page, 'loc_row_errors.csv')
  await expect(page.getByRole('heading', { level: 1 })).toHaveCSS('font-family', /Inter/)
  await expect(page.locator('body')).toHaveCSS('font-family', /Inter/)
  const loaded = await page.evaluate(async () => {
    await document.fonts.ready
    return [...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family)
  })
  expect(loaded.join()).toContain('Inter')
  expect(loaded.join()).not.toContain('Source Serif 4')
  expect(elsewhere).toEqual([])
})

test('every status is written out, not shown by colour alone', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await expect(page.getByTestId('rule-FL05').getByTestId('severity')).toHaveText('Warning')
  await expect(page.getByTestId('rule-FL05').getByTestId('result')).toHaveText('Failed')
  await expect(page.getByTestId('rule-FL01').getByTestId('result')).toHaveText('Passed')
  await checkSample(page, 'loc_fl02_header_only.csv')
  await expect(page.getByTestId('rule-SF04').getByTestId('result')).toHaveText('Not run')
})
