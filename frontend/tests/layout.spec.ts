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

  test('each rule is stacked: name and result first, severity and counts below', async ({ page }) => {
    await checkSample(page, 'loc_row_errors.csv')
    const button = page.getByTestId('rule-SF04').getByRole('button').first()
    const name = await button.locator('.rule-name').boundingBox()
    const result = await button.getByTestId('result').boundingBox()
    const severity = await button.getByTestId('severity').boundingBox()
    const failed = await button.getByTestId('count-Failed').boundingBox()
    expect(Math.abs(name!.y - result!.y)).toBeLessThan(20) // on the same line
    const title = await button.locator('.rule-title').boundingBox()
    expect(severity!.y).toBeGreaterThanOrEqual(title!.y + title!.height - 1) // below the name and note
    expect(failed!.y).toBeGreaterThanOrEqual(title!.y + title!.height - 1)
    // The counts are labelled on a phone, where there is no column heading.
    const label = (id: string) =>
      button.getByTestId(id).evaluate((e) => getComputedStyle(e, '::before').content)
    expect(await label('count-Failed')).toBe('"Failed "')
    expect(await label('count-Not applicable')).toBe('"N/A "')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
    // Nothing inside the card is cut off by its edge either.
    const card = await page.getByRole('region', { name: 'Check results' }).boundingBox()
    const inner = await page.locator('.rules-inner').boundingBox()
    expect(inner!.width).toBeLessThanOrEqual(card!.width)
  })

  test('each affected row is stacked, with its labels, and nothing scrolls sideways', async ({ page }) => {
    await checkSample(page, 'loc_row_errors.csv')
    await page.getByTestId('rule-SF05').click()
    const row = page.getByTestId('affected-row').first()
    await expect(row).toBeVisible()
    const cells = await row.getByRole('cell').all()
    const boxes = await Promise.all(cells.map((c) => c.boundingBox()))
    expect(new Set(boxes.map((b) => Math.round(b!.x))).size).toBe(1) // one above the other
    await expect(cells[1]).toHaveAttribute('data-label', 'Field name')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  })

  test('the report, with its rule buttons, fits the width', async ({ page }) => {
    await checkSample(page, 'loc_row_errors.csv')
    await expect(page.getByTestId('summary-point').first()).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  })
})
