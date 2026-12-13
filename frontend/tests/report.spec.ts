// Section 9: the report appears by itself; if it fails, say why and offer to try again.
// The failures here are faked in the browser. The backend's side is tested with pytest.
import { expect, test, type Page } from '@playwright/test'
import { checkSample } from './helpers'

const REASON = 'The usage limit is reached.'
const FAILED = { status: 'failed', mode: 'mock', report: '', reason: REASON }
const READY = { status: 'ready', mode: 'mock', report: 'The report text.', reason: '' }
const PENDING = { status: 'pending', mode: 'mock', report: '', reason: '' }

const panel = (page: Page) => page.getByRole('region', { name: 'AI report' })

test('the report appears without being asked for', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page)).toContainText('MOCK REPORT.')
})

test('rule results show straight away, and the report when it is ready', async ({ page }) => {
  let ready = false
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({ json: ready ? READY : PENDING }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(page.getByTestId('rule-SF04')).toBeVisible()
  await expect(panel(page)).toContainText('Writing the report…')
  ready = true
  await expect(panel(page)).toContainText('The report text.')
})

test('a failed report shows the reason, and Try again fetches a new one', async ({ page }) => {
  let retries = 0
  await page.route('**/api/oed-sets/*/report', (route) => {
    if (route.request().method() === 'POST') {
      retries += 1
      return route.fulfill({ json: READY })
    }
    return route.fulfill({ json: FAILED })
  })
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page)).toContainText('The report could not be generated')
  await expect(panel(page)).toContainText(REASON)
  await expect(page.getByTestId('rule-SF04')).toBeVisible()

  await panel(page).getByRole('button', { name: 'Try again' }).click()
  await expect(panel(page)).toContainText('The report text.')
  await expect(panel(page)).not.toContainText('could not be generated')
  expect(retries).toBe(1)
})

test('if it fails again, the new reason is shown', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({
      json: route.request().method() === 'POST' ? { ...FAILED, reason: 'Still no.' } : FAILED,
    }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await panel(page).getByRole('button', { name: 'Try again' }).click()
  await expect(panel(page)).toContainText('Still no.')
  await expect(panel(page).getByRole('button', { name: 'Try again' })).toBeVisible()
})

test('if the report cannot be fetched, Try again fetches it', async ({ page }) => {
  let broken = true
  await page.route('**/api/oed-sets/*/report', (route) =>
    broken ? route.abort() : route.continue(),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page)).toContainText('Could not reach the backend.')
  broken = false
  await panel(page).getByRole('button', { name: 'Try again' }).click()
  await expect(panel(page)).toContainText('MOCK REPORT.')
})
