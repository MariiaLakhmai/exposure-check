// Section 9: where things are on the page.
import { expect, test, type Page } from '@playwright/test'
import { checkSample } from './helpers'

async function boxes(page: Page) {
  const box = async (name: string) => (await page.getByRole('region', { name }).boundingBox())!
  return {
    picker: (await page.getByLabel('Sample file').boundingBox())!,
    results: await box('Check results'),
    report: await box('AI report'),
    questions: await box('Questions'),
  }
}

test.describe('on a wide screen', () => {
  test.use({ viewport: { width: 1280, height: 900 } })

  test('results are on the left, report and questions on the right', async ({ page }) => {
    await checkSample(page, 'loc_row_errors.csv')
    await expect(page.getByText('MOCK REPORT.')).toBeVisible()
    const { picker, results, report, questions } = await boxes(page)
    expect(picker.y + picker.height).toBeLessThan(results.y)
    expect(report.x).toBeGreaterThan(results.x + results.width)
    expect(Math.abs(report.y - results.y)).toBeLessThan(2)
    expect(questions.x).toBeCloseTo(report.x, 0)
    expect(questions.y).toBeGreaterThan(report.y + report.height)
  })
})

test.describe('on a narrow screen', () => {
  test.use({ viewport: { width: 375, height: 800 } })

  test('everything is stacked, with no sideways scrolling', async ({ page }) => {
    await checkSample(page, 'loc_row_errors.csv')
    await expect(page.getByText('MOCK REPORT.')).toBeVisible()
    await page.getByTestId('rule-SF04').getByRole('button').first().click()
    await expect(page.getByTestId('affected-row').first()).toBeVisible()
    const { results, report, questions } = await boxes(page)
    expect(report.y).toBeGreaterThan(results.y + results.height)
    expect(questions.y).toBeGreaterThan(report.y + report.height)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  })
})
