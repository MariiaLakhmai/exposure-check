// Section 9: a secondary button downloads the results table as CSV.
import { readFileSync } from 'node:fs'
import { expect, test } from '@playwright/test'
import { checkSample } from './helpers'

test('Export CSV downloads the results table', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Export CSV' }).click()
  const file = await download
  expect(file.suggestedFilename()).toMatch(/^check_results_\d+\.csv$/)
  const text = readFileSync(await file.path(), 'utf-8')
  expect(text).toContain('file,rule_id,rule_name,field,row,line,result,severity,blocked_by,value,message')
  expect(text).toContain('SF04,Wrong data type')
  expect(text).toContain('£260000')
})
