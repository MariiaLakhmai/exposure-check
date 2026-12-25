// Section 9: the Checks & Reports History sidebar. It is closed by default, opens from the ☰ button,
// lists OED sets with a ready report newest first, and shows a history entry without
// running anything again. Ordering and filtering of the list are tested with pytest.
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { checkSample } from './helpers'

const menuButton = (page: Page) => page.getByRole('button', { name: 'Open Checks & Reports History' })
const dialog = (page: Page) => page.getByRole('dialog', { name: 'Checks & Reports History' })

const LIST = [
  {
    oed_set_id: 902,
    uploaded_at: '2026-12-13T22:36:05+00:00',
    files: [{ oed_file_id: 2, file_type: 'Location', file_name: 'newer.csv', row_count: 20 }],
  },
  {
    oed_set_id: 901,
    uploaded_at: '2026-12-12T09:48:00+00:00',
    files: [{ oed_file_id: 1, file_type: 'Location', file_name: 'older.csv', row_count: null }],
  },
]

/** Fake only the list; everything else comes from the real backend. */
async function withList(page: Page, list: unknown) {
  await page.route(
    (url) => url.pathname === '/api/oed-sets',
    (route) =>
      route.request().method() === 'GET' ? route.fulfill({ json: list }) : route.continue(),
  )
}

test('it is closed by default, and the button has an accessible name', async ({ page }) => {
  await page.goto('/')
  await expect(menuButton(page)).toBeVisible()
  await expect(menuButton(page)).toHaveAttribute('aria-expanded', 'false')
  await expect(dialog(page)).toHaveCount(0)
})

test('it opens and closes from the keyboard, and focus goes back to the button', async ({ page }) => {
  await page.goto('/')
  await menuButton(page).focus()
  await page.keyboard.press('Enter')
  await expect(dialog(page)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Close' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(dialog(page)).toHaveCount(0)
  await expect(menuButton(page)).toBeFocused()

  await page.keyboard.press('Space')
  await expect(dialog(page)).toBeVisible()
  await expect(menuButton(page)).toHaveAttribute('aria-expanded', 'true')
})

test('the Close button and the backdrop close it', async ({ page }) => {
  await page.goto('/')
  await menuButton(page).click()
  await page.getByRole('button', { name: 'Close' }).click()
  await expect(dialog(page)).toHaveCount(0)
  await menuButton(page).click()
  await page.mouse.click(900, 400) // outside the panel
  await expect(dialog(page)).toHaveCount(0)
})

test('Tab stays inside the open panel', async ({ page }) => {
  await withList(page, LIST)
  await page.goto('/')
  await menuButton(page).click()
  await expect(dialog(page).getByRole('button', { name: /newer.csv/ })).toBeVisible()
  for (let i = 0; i < 6; i++) {
    await page.keyboard.press('Tab')
    expect(await page.evaluate(() => !!document.activeElement?.closest('[role=dialog]'))).toBe(true)
  }
  await page.keyboard.press('Shift+Tab')
  expect(await page.evaluate(() => !!document.activeElement?.closest('[role=dialog]'))).toBe(true)
})

test('it lists each set with its upload time (UTC), file type, name and row count', async ({ page }) => {
  await withList(page, LIST)
  await page.goto('/')
  await menuButton(page).click()
  const sets = dialog(page).locator('.saved > li')
  await expect(sets).toHaveCount(2)
  await expect(sets.nth(0)).toContainText('13 Dec 2026, 22:36 UTC')
  await expect(sets.nth(0).getByRole('button')).toHaveText('Locationnewer.csv20 rows')
  await expect(sets.nth(1)).toContainText('12 Dec 2026, 09:48 UTC')
  await expect(sets.nth(1)).toContainText('row count unknown: the file could not be read')
})

test('with nothing saved it says so', async ({ page }) => {
  await withList(page, [])
  await page.goto('/')
  await menuButton(page).click()
  await expect(dialog(page)).toContainText('Nothing in the history yet.')
})

test('a failure to load the list is shown', async ({ page }) => {
  await page.route(
    (url) => url.pathname === '/api/oed-sets',
    (route) => route.fulfill({ status: 500, json: {} }),
  )
  await page.goto('/')
  await menuButton(page).click()
  await expect(dialog(page).getByRole('alert')).toContainText('did not answer properly')
})

test('choosing a file shows its saved results and report, and runs nothing again', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await expect(page.getByRole('region', { name: 'AI report' })).toContainText('MOCK REPORT.')
  await checkSample(page, 'loc_clean.csv') // a newer upload, so the first is no longer on screen
  await expect(page.getByTestId('file-name')).toHaveText('loc_clean.csv')

  await menuButton(page).click()
  const entries = dialog(page).getByRole('button', { name: /loc_row_errors.csv/ })
  await expect(entries.first()).toBeVisible()

  const sent: string[] = []
  page.on('request', (r) => {
    if (r.url().includes('/api/') && r.method() !== 'GET') sent.push(`${r.method()} ${r.url()}`)
  })
  await entries.first().click()

  await expect(dialog(page)).toHaveCount(0)
  await expect(page.getByTestId('file-name')).toHaveText('loc_row_errors.csv')
  await expect(page.getByTestId('rule-SF04')).toBeVisible()
  await expect(page.getByRole('region', { name: 'AI report' })).toContainText('Main root causes')
  await expect(page.getByRole('note').filter({ hasText: 'was not run again' })).toContainText('UTC')
  await expect(page.getByLabel('Your question')).toHaveCount(0) // no questions on a history entry
  await expect(page.getByRole('link', { name: 'Export CSV' })).toBeVisible()
  expect(sent).toEqual([]) // no upload, no new report, no question
})

test('the set on screen is marked in the list', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await menuButton(page).click()
  await expect(dialog(page).locator('[aria-current=true]').first()).toContainText('loc_row_errors.csv')
})

test('a new upload shows its own status and Try again on the main screen', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({
      json: { status: 'failed', mode: 'mock', report: '', reason: 'The usage limit is reached.' },
    }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(page.getByText('The report could not be generated')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Try again' })).toBeVisible()
})

test('the open panel and a shown history entry have no accessibility problems', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await menuButton(page).click()
  await expect(dialog(page)).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  const open = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(open.violations).toEqual([])
  await page.keyboard.press('Escape')

  await checkSample(page, 'loc_clean.csv')
  await menuButton(page).click()
  await dialog(page).getByRole('button', { name: /loc_row_errors.csv/ }).first().click()
  await expect(page.getByRole('note').filter({ hasText: 'was not run again' })).toBeVisible()
  const saved = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(saved.violations).toEqual([])
})
