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
    const [where, field, value, result, message] = await row.getByRole('cell').allInnerTexts()
    lines.push({ where, field, value, result, message })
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
      for (const line of notRun) expect(line.message).toContain(`Blocked by ${rule.blockedBy} (`)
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

test('the opened rule shows its ID and name above its rows, with what it checks', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await openRule(page, 'SF04')
  await expect(page.getByTestId('rule-SF04').getByTestId('name')).toHaveText('SF04 Wrong data type')
  await expect(page.getByTestId('affected-SF04')).toContainText('What it checks.')
  await expect(page.getByTestId('affected-SF04').getByRole('columnheader')).toHaveText([
    'Row number',
    'Field name',
    'Value in file',
    'Result',
    'Message',
  ])
})

test('failed rows come first, each group in row order', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const lines = await openRule(page, 'SF05')
  expect(lines.map((l) => [l.result, l.where])).toEqual([
    ['Failed', '9'], ['Failed', '10'], ['Failed', '11'], ['Failed', '12'],
    ['Not run', '5'], ['Not run', '6'], ['Not run', '7'], ['Not run', '8'],
  ])
})

test('clicking the rule again hides its rows', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await openRule(page, 'SF04')
  await page.getByTestId('rule-SF04').click()
  await expect(page.getByTestId('affected-SF04')).toHaveCount(0)
})

test('field names such as NumberOfStoreys are not broken across lines', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF05').click()
  const cell = page.getByTestId('affected-SF05').getByRole('cell', { name: 'NumberOfStoreys', exact: true })
  const lines = await cell.evaluate((e) => {
    const range = document.createRange()
    range.selectNodeContents(e)
    return new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size
  })
  expect(lines).toBe(1)
  await expect(cell).toHaveCSS('white-space', 'nowrap')
})
