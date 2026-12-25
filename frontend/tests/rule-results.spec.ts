// Section 9: choosing or uploading a file shows one line per rule.
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'
import { ALL_FILES, checkSample, expectedFor, RULE_NAMES } from './helpers'

for (const file of ALL_FILES) {
  test(`rule results match the answer key: ${file}`, async ({ page }) => {
    await checkSample(page, file)
    const expected = expectedFor(file)
    expect(expected).toHaveLength(10)
    for (const rule of expected) {
      const line = page.getByTestId(`rule-${rule.ruleId}`)
      await expect(line.getByTestId('result')).toHaveText(rule.result)
      if (rule.blockedBy) {
        // Only the field checks show counts; the message is in the opened rule.
        if (rule.ruleId.startsWith('SF')) {
          await expect(line.getByTestId('count-Not run')).not.toHaveText('0')
        }
        await line.click()
        await expect(page.getByTestId(`affected-${rule.ruleId}`)).toContainText(
          `Blocked by ${rule.blockedBy} (`,
        )
        await line.click()
      }
    }
  })
}

test('each field check shows severity and the four counts; its message is in the opened rule', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const line = page.getByTestId('rule-SF05')
  await expect(line.getByTestId('severity')).toHaveText('Error')
  await expect(line.getByTestId('count-Failed')).toHaveText('4')
  await expect(line.getByTestId('count-Not run')).toHaveText('4')
  await expect(line.getByTestId('count-Not applicable')).toHaveText(/^\d+$/)
  await expect(line.getByTestId('count-Passed')).toHaveText(/^\d+$/)
  await line.click()
  await expect(page.getByTestId('affected-SF05')).toContainText('Blocked by SF04 (Wrong data type)')
})

test('every rule is listed with its ID and name', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  expect(RULE_NAMES).toHaveLength(10)
  for (const [id, name] of RULE_NAMES) {
    await expect(page.getByTestId(`rule-${id}`).getByTestId('name')).toContainText(`${id} ${name}`)
  }
})

test('uploading a file runs the checks straight away', async ({ page }) => {
  await page.goto('/')
  await page
    .getByLabel('Upload Location CSV')
    .setInputFiles(fileURLToPath(new URL('../../testdata/loc_row_errors.csv', import.meta.url)))
  await expect(page.getByTestId('file-name')).toHaveText('loc_row_errors.csv')
  await expect(page.getByText('20 rows')).toBeVisible()
  await expect(page.getByTestId('rule-SF04').getByTestId('result')).toHaveText('Failed')
})

test('says the row count is unknown when the file cannot be read', async ({ page }) => {
  await checkSample(page, 'loc_fl01_ragged_rows.csv')
  await expect(page.getByText('row count unknown')).toBeVisible()
})

test('says so when the backend cannot be reached', async ({ page }) => {
  await page.route('**/api/oed-sets', (route) => route.abort())
  await page.goto('/')
  await page.getByLabel('Sample file').selectOption('loc_clean.csv')
  await page.getByRole('button', { name: 'Check sample' }).click()
  await expect(page.getByRole('alert')).toHaveText('Could not reach the backend. Is it running?')
})
