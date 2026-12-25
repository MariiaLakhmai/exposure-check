// Section 9: each rule's description is in the opened rule ("What it checks"), and an "i" next to
// "Check results" explains the four results when hovered or clicked.
import { expect, test, type Page } from '@playwright/test'
import { checkSample, RULE_NAMES } from './helpers'

const icon = (page: Page) => page.getByRole('button', { name: 'What the four results mean' })
const heading = (page: Page) => page.getByRole('heading', { name: 'Check results' })

test.beforeEach(async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
})

test('every rule describes what it checks when opened', async ({ page }) => {
  for (const [id] of RULE_NAMES) {
    await page.getByTestId(`rule-${id}`).click()
    await expect(page.getByTestId(`affected-${id}`)).toContainText(/What it checks\. (Checks|Looks) .{20,}\./)
    await page.getByTestId(`rule-${id}`).click()
  }
})

test('the "i" explains the four results, in the agreed words', async ({ page }) => {
  await icon(page).hover()
  const tip = page.getByRole('tooltip')
  await expect(tip).toContainText('Failed: the check ran and found a problem.')
  await expect(tip).toContainText('Not run: the check was skipped because another rule failed first.')
  await expect(tip).toContainText(
    'N/A (not applicable): there was nothing to check, such as an empty optional value.',
  )
  await expect(tip).toContainText('Passed: the check ran and found no problem.')
  await expect(tip).toBeInViewport({ ratio: 1 })
})

test('moving away hides it', async ({ page }) => {
  await icon(page).hover()
  await expect(page.getByRole('tooltip')).toBeVisible()
  await page.getByLabel('Sample file').hover()
  await expect(page.getByRole('tooltip')).toHaveCount(0)
})

test('clicking keeps it open', async ({ page }) => {
  await icon(page).click()
  await page.getByLabel('Sample file').hover()
  await expect(page.getByRole('tooltip')).toContainText('Failed:')
})

for (const [how, close] of [
  ['clicking the icon again', (page: Page) => icon(page).click()],
  ['clicking elsewhere', (page: Page) => heading(page).click()],
  ['pressing Escape', (page: Page) => page.keyboard.press('Escape')],
] as const) {
  test(`${how} closes it`, async ({ page }) => {
    await icon(page).click()
    await expect(page.getByRole('tooltip')).toBeVisible()
    await close(page)
    await expect(page.getByRole('tooltip')).toHaveCount(0)
  })
}
