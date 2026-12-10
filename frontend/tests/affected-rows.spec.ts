// Section 9: clicking a rule shows the affected rows: row, field, value, message.
import { expect, test, type Page } from '@playwright/test'
import { ALL_FILES, checkSample, expectedFor } from './helpers'

/** Click a rule and return what its table of affected rows says. */
async function openRule(page: Page, ruleId: string) {
  await page.getByTestId(`rule-${ruleId}`).click()
  const panel = page.getByTestId(`affected-${ruleId}`)
  await expect(
    panel.getByTestId('affected-row').first().or(panel.getByText('No affected rows.')),
  ).toBeVisible()
  const lines = []
  for (const row of await panel.getByTestId('affected-row').all()) {
    const [rule, where, field, value, result, message] = await row.getByRole('cell').allInnerTexts()
    lines.push({ rule, where, field, value, result, message })
  }
  return lines
}

const sorted = (values: Iterable<number>) => [...new Set(values)].sort((a, b) => a - b)

for (const file of ALL_FILES) {
  test(`affected rows match the answer key: ${file}`, async ({ page }) => {
    await checkSample(page, file)
    for (const rule of expectedFor(file)) {
      const lines = await openRule(page, rule.ruleId)
      const failed = lines.filter((l) => l.result === 'Failed')
      const notRun = lines.filter((l) => l.result === 'Not run')
      expect(failed.length + notRun.length).toBe(lines.length)
      expect(failed.length > 0).toBe(rule.result === 'Failed')
      expect(notRun.length > 0).toBe(rule.blockedBy !== '')

      const rows = (of: typeof lines) => sorted(of.flatMap((l) => (/^\d+$/.test(l.where) ? [Number(l.where)] : [])))
      expect(rows(failed)).toEqual(rule.failedRows)
      expect(
        sorted(failed.flatMap((l) => (l.where.startsWith('Line ') ? [Number(l.where.slice(5))] : []))),
      ).toEqual(rule.failedLines)
      if (rule.failedField) expect(failed.map((l) => l.field)).toContain(rule.failedField)
      for (const line of notRun) expect(line.message).toContain(`blocked by ${rule.blockedBy}`)
      if (rule.blockedRows.length) expect(rows(notRun)).toEqual(rule.blockedRows)
      if (rule.blockedField) {
        expect(new Set(notRun.map((l) => l.field))).toEqual(new Set([rule.blockedField]))
      }
    }
  })
}

test('shows the value exactly as it is in the file', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const lines = await openRule(page, 'SF04')
  expect(lines.map((l) => [l.where, l.field, l.value])).toContainEqual(['5', 'BuildingTIV', '£260000'])
})

test('every affected row shows the rule ID and name', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const lines = await openRule(page, 'SF04')
  expect(lines.map((l) => l.rule)).toEqual(Array(4).fill('SF04 Wrong data type'))
})

test('clicking the rule again hides its rows', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await openRule(page, 'SF04')
  await page.getByTestId('rule-SF04').click()
  await expect(page.getByTestId('affected-SF04')).toHaveCount(0)
})
