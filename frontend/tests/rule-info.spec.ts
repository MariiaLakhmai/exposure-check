// Section 9: each rule has an info icon that explains it when hovered or clicked.
import { expect, test, type Page } from '@playwright/test'
import { checkSample, RULE_NAMES } from './helpers'

const icon = (page: Page, id: string, name: string) =>
  page.getByRole('button', { name: `About ${id} ${name}` })
const sf04 = (page: Page) => icon(page, 'SF04', 'Wrong data type')

test.beforeEach(async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
})

test('every rule has a description', async ({ page }) => {
  await expect(page.getByRole('tooltip')).toHaveCount(0)
  for (const [id, name] of RULE_NAMES) {
    await icon(page, id, name).hover()
    await expect(page.getByRole('tooltip')).toHaveText(/^(Checks|Looks) .{20,}\.$/)
  }
})

test('hovering shows the description, and moving away hides it', async ({ page }) => {
  await sf04(page).hover()
  await expect(page.getByRole('tooltip')).toContainText('the right kind')
  await expect(page.getByRole('tooltip')).toBeInViewport({ ratio: 1 })
  await page.getByRole('heading', { name: 'Check results' }).hover()
  await expect(page.getByRole('tooltip')).toHaveCount(0)
})

test('clicking keeps it open without opening the rows', async ({ page }) => {
  await sf04(page).click()
  await page.getByRole('heading', { name: 'Check results' }).hover()
  await expect(page.getByRole('tooltip')).toContainText('the right kind')
  await expect(page.getByTestId('affected-SF04')).toHaveCount(0)
})

for (const [how, close] of [
  ['clicking the icon again', (page: Page) => sf04(page).click()],
  ['clicking elsewhere', (page: Page) => page.getByRole('heading', { name: 'Check results' }).click()],
  ['pressing Escape', (page: Page) => page.keyboard.press('Escape')],
] as const) {
  test(`${how} closes it`, async ({ page }) => {
    await sf04(page).click()
    await expect(page.getByRole('tooltip')).toBeVisible()
    await close(page)
    await expect(page.getByRole('tooltip')).toHaveCount(0)
  })
}
