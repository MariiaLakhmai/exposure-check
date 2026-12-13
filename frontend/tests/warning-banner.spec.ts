// Section 9: a banner when a Blocking rule fails, between the file picker and the results.
import { expect, test } from '@playwright/test'
import { ALL_FILES, checkSample, expectedFor, RULE_NAMES } from './helpers'

const BLOCKING = ['FL01', 'FL02', 'FL04', 'SF01'] // severity Blocking in section 3
const names = new Map(RULE_NAMES.map(([id, name]) => [id, name]))

for (const file of ALL_FILES) {
  test(`warning banner matches the answer key: ${file}`, async ({ page }) => {
    await checkSample(page, file)
    const failed = expectedFor(file).filter(
      (r) => r.result === 'Failed' && BLOCKING.includes(r.ruleId),
    )
    const banner = page.getByRole('region', { name: 'Warning' })
    if (failed.length === 0) {
      await expect(banner).toHaveCount(0)
      return
    }
    await expect(banner).toContainText('Warning: some checks could not run')
    await expect(banner.getByRole('listitem')).toHaveCount(failed.length)
    for (const { ruleId } of failed) {
      await expect(banner).toContainText(`${ruleId} ${names.get(ruleId)}`)
    }
  })
}

test('the banner is below the file picker and above the results', async ({ page }) => {
  await checkSample(page, 'loc_sf01_missing_column.csv')
  const picker = (await page.getByLabel('Sample file').boundingBox())!
  const banner = (await page.getByRole('region', { name: 'Warning' }).boundingBox())!
  const results = (await page.getByRole('region', { name: 'Check results' }).boundingBox())!
  expect(banner.y).toBeGreaterThan(picker.y + picker.height)
  expect(results.y).toBeGreaterThan(banner.y + banner.height)
})
