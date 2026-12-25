// Section 9: text meets accessibility contrast. Checked with axe, a standard checker,
// against the WCAG AA rules.
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { checkSample } from './helpers'

async function problems(page: Page) {
  await page.evaluate(() => document.fonts.ready)
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  return violations.map((v) => ({ rule: v.id, where: v.nodes.map((n) => n.target.join(' ')) }))
}

test('before a file is chosen', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByLabel('Sample file')).toBeVisible()
  expect(await problems(page)).toEqual([])
})

// Between them these show every status colour. The last one also has the warning banner.
for (const file of ['loc_row_errors.csv', 'loc_blank_optional.csv', 'loc_fl02_header_only.csv']) {
  test(`results, affected rows, report and an answer: ${file}`, async ({ page }) => {
    await checkSample(page, file)
    await expect(page.getByText('MOCK REPORT.')).toBeVisible()
    await page.getByLabel('Your question').fill('Why?')
    await page.getByRole('button', { name: 'Ask' }).click()
    await expect(page.getByText('MOCK ANSWER.')).toBeVisible()
    await page.getByTestId('rule-SF05').click()
    await expect(page.getByTestId('affected-SF05')).not.toContainText('Loading')
    expect(await problems(page)).toEqual([])
  })
}

test('the four-results explanation and a failed report', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({ json: { status: 'failed', report: '', reason: 'The usage limit is reached.' } }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(page.getByText('The report could not be generated')).toBeVisible()
  await page.getByRole('button', { name: 'What the four results mean' }).click()
  await expect(page.getByRole('tooltip')).toBeVisible()
  expect(await problems(page)).toEqual([])
})
