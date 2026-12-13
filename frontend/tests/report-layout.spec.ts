// Section 9: the AI report is laid out for scanning: cards, badges, bold labels, AI insights
// set apart, and a highlighted verdict. If the text is not in the exact format it is plain.
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { ALL_FILES, checkSample } from './helpers'

const panel = (page: Page) => page.getByRole('region', { name: 'AI report' })

test('the three parts have headings, in order', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const headings = await panel(page).getByRole('heading', { level: 3 }).allTextContents()
  expect(headings).toEqual(['Top issues', 'Patterns', 'Verdict'])
})

test('each issue is a card with the rule name, a severity badge and bold labels', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const cards = panel(page).getByTestId('issue')
  await expect(cards).toHaveCount(5)
  const first = cards.first()
  await expect(first.getByRole('heading', { level: 4 })).toHaveText('SF04 Wrong data type')
  await expect(first.locator('.badge')).toHaveText('Error')
  const labels = await first.locator('dt').allTextContents()
  expect(labels).toEqual(['What', 'Possible root cause', 'Possible impact', 'Next'])
  for (const dt of await first.locator('dt').all()) {
    expect(Number(await dt.evaluate((e) => getComputedStyle(e).fontWeight))).toBeGreaterThanOrEqual(600)
  }
})

test('a Blocking issue has a Blocking badge', async ({ page }) => {
  await checkSample(page, 'loc_fl02_header_only.csv')
  await expect(panel(page).getByTestId('issue').first().locator('.badge')).toHaveText('Blocking')
})

test('the AI insight is set apart from the fixed wording, with its label', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const insights = panel(page).getByTestId('issue').first().locator('.insight')
  await expect(insights).toHaveCount(3)
  await expect(insights.first().locator('.insight-label')).toHaveText('AI insight (mock)')
  await expect(insights.first()).toContainText('not written, no AI was used.')
  // The fixed wording is outside the insight box.
  await expect(panel(page).getByTestId('issue').first().locator('dd').nth(1)).toContainText(
    'The values were exported with formatting, or typed by hand.',
  )
})

test('field names, row numbers and example values are highlighted', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const what = panel(page).getByTestId('issue').first().locator('dd').first()
  await expect(what.locator('.hl-field').first()).toHaveText('BuildingTIV')
  await expect(what.locator('.hl-rows').first()).toHaveText('row 5')
  await expect(what.locator('.hl-value')).toHaveText("'£260000'")
  await expect(panel(page).locator('.patterns .hl-field').first()).toBeVisible()
})

const VERDICTS: [string, string, string][] = [
  ['loc_clean.csv', 'Yes', 'yes'],
  ['loc_row_errors.csv', 'Not yet', 'not-yet'],
  ['loc_fl02_header_only.csv', 'No', 'no'],
]
for (const [file, answer, cls] of VERDICTS) {
  test(`the verdict asks the question and answers ${answer}: ${file}`, async ({ page }) => {
    await checkSample(page, file)
    await expect(panel(page).locator('.verdict-question')).toHaveText(
      'Can this file be used for modelling?',
    )
    const shown = panel(page).getByTestId('verdict-answer')
    await expect(shown).toHaveText(answer) // the words, not only the colour
    await expect(shown).toHaveClass(new RegExp(`\\b${cls}\\b`))
  })
}

test('a clean file says None for the issues and patterns', async ({ page }) => {
  await checkSample(page, 'loc_clean.csv')
  await expect(panel(page).getByTestId('issue')).toHaveCount(0)
  await expect(panel(page).getByText('None', { exact: true })).toHaveCount(2)
})

test('text that does not follow the format is shown as plain text', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({ json: { status: 'ready', report: 'Top issues\nSomething else.', reason: '' } }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).locator('.report-text')).toContainText('Something else.')
  await expect(panel(page).getByTestId('issue')).toHaveCount(0)
})

const HOSTILE = `<img src=x onerror="window.pwned=1">`
const REPORT = [
  'Top issues',
  '1. SF04 Wrong data type (Error)',
  `   What: 1 value in 1 row: BuildingTIV (row 5). Example: '${HOSTILE}' in BuildingTIV, row 5.`,
  `   Possible root cause: Fixed. AI insight: <b onclick="window.pwned=1">bold</b> ${HOSTILE}`,
  '   Possible impact: Fixed. AI insight: None.',
  '   Next: Fixed. AI insight: None.',
  '',
  'Patterns',
  'None',
  '',
  'Verdict',
  'Not yet.',
  'Biggest blocker: SF04 Wrong data type, which affects 1 row.',
  'Checks not run: None.',
].join('\n')

test('the AI text and file values are shown as text, never as HTML', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({ json: { status: 'ready', report: REPORT, reason: '' } }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).getByTestId('issue')).toHaveCount(1) // it was laid out, not plain
  await expect(panel(page)).toContainText(HOSTILE)
  await expect(panel(page)).toContainText('<b onclick="window.pwned=1">bold</b>')
  await expect(panel(page).locator('img, b')).toHaveCount(0)
  expect(await page.evaluate(() => (window as unknown as { pwned?: number }).pwned)).toBeUndefined()
})

test('the laid-out report has no accessibility problems', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({ json: { status: 'ready', report: REPORT, reason: '' } }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await page.evaluate(() => document.fonts.ready)
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(violations).toEqual([])
})

test('a report with format problems is shown as plain text, with the warning', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({
      json: {
        status: 'ready',
        report: REPORT,
        reason: '',
        format_problems: ["The heading 'Patterns' is missing."],
      },
    }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).getByRole('note')).toContainText("The heading 'Patterns' is missing.")
  await expect(panel(page).locator('.report-view')).toHaveCount(0)
  await expect(panel(page).locator('.report-text')).toContainText('Top issues')
})

// The screen reads the same text the backend writes, so every real report must be laid out.
for (const file of ALL_FILES) {
  test(`the real report is laid out, not shown as plain text: ${file}`, async ({ page }) => {
    await checkSample(page, file)
    await expect(panel(page).getByTestId('verdict-answer')).toBeVisible()
    await expect(panel(page).locator('.report-text')).toHaveCount(0)
  })
}
