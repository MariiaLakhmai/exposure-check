// Section 9: the AI report (right) is about the whole file: the verdict, the AI's summary, and
// the patterns. What it says about one rule is on the left, in the opened rule. If the text is
// not in the exact format it is shown as plain text.
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { ALL_FILES, checkSample } from './helpers'

const panel = (page: Page) => page.getByRole('region', { name: 'AI report' })
const left = (page: Page) => page.getByRole('region', { name: 'Check results' })
const tab = (page: Page, name: RegExp) => page.getByRole('group', { name: 'Show' }).getByRole('button', { name })

const HOSTILE = `<img src=x onerror="window.pwned=1">`
const issue = (n: number, rule: string, insight: string) => [
  `${n}. ${rule} (Error)`,
  `   What: 1 value in 1 row: BuildingTIV (row 5). Example: '${HOSTILE}' in BuildingTIV, row 5.`,
  `   Possible root cause: Fixed. AI insight: ${insight}`,
  '   Possible impact: Fixed. AI insight: Impact for this case.',
  '   Next: Fixed. AI insight: None.',
]
const TOP = ['Top issues', ...issue(1, 'SF04 Wrong data type', `<b onclick="window.pwned=1">bold</b> ${HOSTILE}`)]
const PATTERNS = [
  'Patterns',
  '- BuildingTIV fails more than one rule: SF04 Wrong data type (row 5) and SF05 Outside OED valid range (row 11).',
  '- SF04 Wrong data type fails in 4 different fields: BuildingTIV, ContentsTIV, OtherTIV, YearBuilt.',
]
const SUMMARY = [
  'Summary',
  'Main root causes:',
  `- Values look hand-typed ${HOSTILE}. [SF04, SF08]`,
  '- Some codes may be local ones. [SF07a]',
  'Overall impact:',
  '- Some rows cannot be used as written. [SF04, SF05]',
  'Next steps:',
  '- Ask the sender for a re-export. [SF04]',
  '- Ask the sender for the missing values. [SF02]',
]
const verdict = (answer: string) => [
  'Verdict',
  `${answer}.`,
  'Biggest blocker: SF04 Wrong data type, which affects 1 row.',
  'Checks not run: None.',
]
const NEW = [...TOP, '', ...PATTERNS, '', ...SUMMARY, '', ...verdict('Not yet')].join('\n')
// A report saved before the Summary existed.
const OLD = [...TOP, '', ...PATTERNS, '', ...verdict('Not yet')].join('\n')

async function fakeReport(page: Page, report: string, extra: object = {}) {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({ json: { status: 'ready', report, reason: '', ...extra } }),
  )
}

test('the right side has the summary and patterns, and no list of top issues', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const headings = await panel(page).getByRole('heading', { level: 3 }).allTextContents()
  expect(headings).toEqual(['Main root causes', 'Overall impact', 'Next steps', 'Patterns'])
  await expect(panel(page).getByTestId('issue')).toHaveCount(0)
  await expect(panel(page).getByText('Top issues')).toHaveCount(0)
})

test('the verdict box comes first, then the three summary parts, then the patterns', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const order = await panel(page).evaluate((root) =>
    [...root.querySelectorAll('.verdict, h3')].map((e) => e.textContent?.slice(0, 22)),
  )
  expect(order[0]).toContain('Can this file be used')
  expect(order.slice(1)).toEqual(['Main root causes', 'Overall impact', 'Next steps', 'Patterns'])
})

test('each summary part has the purple "Written by AI" label beside its heading', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv') // a mock report too
  const labels = panel(page).locator('.ai-label')
  await expect(labels).toHaveCount(3)
  await expect(labels.first()).toHaveText('Written by AI')
  await expect(labels.first()).toHaveCSS('background-color', 'rgb(239, 236, 253)')
  await expect(labels.first()).toHaveCSS('color', 'rgb(53, 36, 122)')
})

test('a mock report says plainly that the summary was not written by AI', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).locator('.mock-banner')).toContainText('MOCK REPORT.')
  await expect(panel(page).getByTestId('summary-point')).toHaveText([
    /Not written, no AI was used\./,
    /Not written, no AI was used\./,
    /Not written, no AI was used\./,
  ])
  await expect(panel(page)).not.toContainText('(mock)')
})

test('a real report: points, numbered next steps, and a button for each rule', async ({ page }) => {
  await fakeReport(page, NEW)
  await checkSample(page, 'loc_row_errors.csv')
  const points = panel(page).getByTestId('summary-point')
  await expect(points).toHaveCount(5)
  await expect(points.first()).toContainText('Values look hand-typed')
  const buttons = points.first().getByRole('button')
  await expect(buttons).toHaveText(['SF04 Wrong data type', 'SF08 Invalid date'])
  // Bullets for the first two parts, numbers for the next steps.
  expect(await panel(page).locator('.mark').allTextContents()).toEqual(['•', '•', '•', '1', '2'])
})

test('the rule buttons open that rule on the left', async ({ page }) => {
  await fakeReport(page, NEW)
  await checkSample(page, 'loc_row_errors.csv')
  await panel(page).getByTestId('open-SF07a').click()
  await expect(page.getByTestId('rule-SF07a').getByRole('button').first()).toHaveAttribute('aria-expanded', 'true')
  await expect(page.getByTestId('affected-SF07a')).toBeVisible()
  await panel(page).getByTestId('summary-point').nth(2).getByTestId('open-SF05').click()
  await expect(page.getByTestId('affected-SF05')).toBeVisible()
  await expect(page.getByTestId('affected-SF07a')).toHaveCount(0)
})

test('a rule button clears the filter, the search and the closed group that hide the rule', async ({ page }) => {
  await fakeReport(page, NEW)
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByRole('button', { name: /^Field checks/ }).click() // close the group
  await tab(page, /^Passed/).click() // SF04 failed, so the filter hides it
  await page.getByLabel('Find a rule or field').fill('Latitude') // and so does the search
  await expect(page.getByTestId('rule-SF04')).toHaveCount(0)
  await panel(page).getByTestId('open-SF04').first().click()

  await expect(page.getByTestId('rule-SF04')).toBeVisible()
  await expect(page.getByTestId('affected-SF04')).toBeVisible()
  await expect(tab(page, /^All/)).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByLabel('Find a rule or field')).toHaveValue('')
  await expect(page.getByRole('button', { name: /^Field checks/ })).toHaveAttribute('aria-expanded', 'true')
})

test('a closed group is opened by a rule button, even when the rule is already the open one', async ({ page }) => {
  await fakeReport(page, NEW)
  await checkSample(page, 'loc_row_errors.csv')
  await panel(page).getByTestId('open-SF04').first().click()
  await page.getByRole('button', { name: /^Field checks/ }).click()
  await expect(page.getByTestId('rule-SF04')).toHaveCount(0)
  await panel(page).getByTestId('open-SF04').first().click()
  await expect(page.getByTestId('affected-SF04')).toBeVisible()
})

test('the patterns are a table, split at the colon, in the saved words', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const table = panel(page).getByRole('table', { name: 'Patterns' })
  await expect(table.getByRole('columnheader')).toHaveText(['Repeated problem', 'Where'])
  const rows = table.getByTestId('pattern')
  await expect(rows).toHaveCount(5)
  await expect(rows.first().getByRole('cell')).toHaveText([
    'BuildingTIV fails more than one rule',
    'SF04 Wrong data type (row 5) and SF05 Outside OED valid range (row 11)',
  ])
  await expect(rows.nth(1).getByRole('cell').first()).toHaveText('SF02 Required value blank fails in 3 different fields')
})

const VERDICTS: [string, string, string, string][] = [
  ['loc_clean.csv', 'Yes', 'rgb(224, 243, 230)', 'rgb(18, 63, 34)'],
  ['loc_row_errors.csv', 'Not yet', 'rgb(253, 239, 203)', 'rgb(74, 50, 0)'],
  ['loc_fl02_header_only.csv', 'No', 'rgb(252, 228, 225)', 'rgb(101, 22, 16)'],
]
for (const [file, answer, background, color] of VERDICTS) {
  test(`the verdict box asks the question and answers ${answer}: ${file}`, async ({ page }) => {
    await checkSample(page, file)
    const box = panel(page).locator('.verdict')
    await expect(box.locator('.verdict-question')).toHaveText('Can this file be used for modelling?')
    await expect(panel(page).getByTestId('verdict-answer')).toHaveText(answer) // the words, not only the colour
    await expect(box).toHaveCSS('background-color', background)
    await expect(box).toHaveCSS('color', color)
    // Both lines always show, even when they say None.
    await expect(box).toContainText('Biggest blocker:')
    await expect(box).toContainText('Checks not run:')
  })
}

test('a clean file: Yes with its note, and None everywhere else', async ({ page }) => {
  await checkSample(page, 'loc_clean.csv')
  await expect(panel(page).locator('.verdict')).toContainText('It does not mean the data is correct.')
  await expect(panel(page).locator('.verdict')).toContainText('Biggest blocker: None.')
  await expect(panel(page).locator('.verdict')).toContainText('Checks not run: None.')
  await expect(panel(page).getByTestId('summary-point')).toHaveCount(0)
  await expect(panel(page).getByText('None', { exact: true })).toHaveCount(4) // 3 parts and Patterns
  // Code writes "None", so there is no "Written by AI" label.
  await expect(panel(page).locator('.ai-label')).toHaveCount(0)
})

test('Biggest blocker and Checks not run name the real blocker and the skipped checks', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const box = panel(page).locator('.verdict')
  await expect(box).toContainText('Biggest blocker: SF04 Wrong data type, which affects 4 rows.')
  await expect(box).toContainText('Checks not run: SF05 Outside OED valid range on 4 values in')
})

// ---- the AI's insights, in the opened rule on the left
test('a failed rule shows its fixed wording at once, and the AI insight in a purple box', async ({ page }) => {
  await fakeReport(page, NEW)
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF04').click()
  const causes = page.getByTestId('affected-SF04').locator('.cause')
  await expect(causes.locator('h4')).toHaveText(['Possible root cause', 'Possible impact', 'Next'])
  await expect(causes.first()).toContainText('The values were exported with formatting, or typed by hand.')
  const box = causes.nth(1).locator('.insight')
  await expect(box).toHaveText('AI insight: Impact for this case.')
  await expect(box.locator('strong')).toHaveText('AI insight:')
  await expect(box).toHaveCSS('background-color', 'rgb(239, 236, 253)')
  await expect(box).toHaveCSS('color', 'rgb(53, 36, 122)')
})

test('in the opened rule the order is what it checks, the rows, then the three parts side by side', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF04').click()
  await expect(page.getByTestId('affected-row').first()).toBeVisible() // wait for the rows
  const order = await page.getByTestId('affected-SF04').evaluate((root) =>
    [...root.querySelectorAll('strong, table, .causes')].map((e) => e.tagName + ':' + e.textContent?.slice(0, 12)),
  )
  expect(order[0]).toBe('STRONG:What it chec')
  expect(order[1].startsWith('TABLE')).toBe(true)
  expect(order[2].startsWith('DIV')).toBe(true)
  const tops = await page.getByTestId('affected-SF04').locator('.cause').evaluateAll((els) => els.map((e) => Math.round(e.getBoundingClientRect().top)))
  expect(new Set(tops).size).toBe(1) // side by side
})

test('a rule that is not one of the top issues shows the fixed wording and no insight box', async ({ page }) => {
  await fakeReport(page, NEW) // the report's top issues are only SF04
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF05').click()
  await expect(page.getByTestId('affected-SF05').locator('.cause')).toHaveCount(3)
  await expect(page.getByTestId('affected-SF05').locator('.insight')).toHaveCount(0)
})

test('a rule that did not fail shows no wording and no insight', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF01').click()
  await expect(page.getByTestId('affected-SF01').locator('.cause')).toHaveCount(0)
})

test('a mock insight says it is a placeholder, without "(mock)" on screen', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF04').click()
  const box = page.getByTestId('affected-SF04').locator('.insight').first()
  await expect(box).toHaveText('AI insight: not written, no AI was used.')
  await expect(left(page)).not.toContainText('(mock)')
})

test('while the report is being written the opened rule says so', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) => route.fulfill({ json: { status: 'pending', report: '', reason: '' } }))
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF04').click()
  const causes = page.getByTestId('affected-SF04').locator('.cause')
  await expect(causes.first()).toContainText('The values were exported with formatting')
  await expect(page.getByTestId('affected-SF04').getByText('Writing AI insight…')).toHaveCount(3)
  await expect(panel(page).getByText('Writing the report…')).toBeVisible()
})

test('if the report fails the opened rule shows the fixed wording only', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({ json: { status: 'failed', report: '', reason: 'The usage limit is reached.' } }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF04').click()
  await expect(panel(page).getByRole('button', { name: 'Try again' })).toBeVisible()
  await expect(page.getByTestId('affected-SF04').locator('.cause')).toHaveCount(3)
  await expect(page.getByTestId('affected-SF04').locator('.insight')).toHaveCount(0)
  await expect(page.getByTestId('affected-SF04')).not.toContainText('Writing AI insight')
})

// ---- reports saved before the Summary existed
test('an old report is laid out with the verdict and patterns only, and no warning', async ({ page }) => {
  await fakeReport(page, OLD, { format_problems: [], unverified_numbers: [] })
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).getByTestId('verdict-answer')).toHaveText('Not yet')
  await expect(panel(page).getByRole('heading', { level: 3 }).allTextContents()).resolves.toEqual(['Patterns'])
  await expect(panel(page).getByTestId('summary-section')).toHaveCount(0)
  await expect(panel(page).getByRole('note')).toHaveCount(0)
  await expect(panel(page).locator('.report-text')).toHaveCount(0)
  // Its insights still show in the opened rule.
  await page.getByTestId('rule-SF04').click()
  await expect(page.getByTestId('affected-SF04').locator('.insight').nth(1)).toHaveText('AI insight: Impact for this case.')
})

// ---- text that cannot be laid out
test('text that does not follow the format is shown as plain text', async ({ page }) => {
  await fakeReport(page, 'Top issues\nSomething else.')
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).locator('.report-text')).toContainText('Something else.')
  await expect(panel(page).getByTestId('verdict-answer')).toHaveCount(0)
})

test('a summary point with no rule IDs is not laid out, it is plain text', async ({ page }) => {
  await fakeReport(page, NEW.replace('[SF04, SF08]', ''))
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).locator('.report-text')).toBeVisible()
})

test('a report with format problems is shown as plain text, with the warning', async ({ page }) => {
  await fakeReport(page, NEW, { format_problems: ["The heading 'Patterns' is missing."] })
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).getByRole('note')).toContainText("The heading 'Patterns' is missing.")
  await expect(panel(page).locator('.report-view')).toHaveCount(0)
  await expect(panel(page).locator('.report-text')).toContainText('Top issues')
})

test('the AI text and file values are shown as text, never as HTML', async ({ page }) => {
  await fakeReport(page, NEW)
  await checkSample(page, 'loc_row_errors.csv')
  await expect(panel(page).getByTestId('summary-point').first()).toContainText(HOSTILE)
  await page.getByTestId('rule-SF04').click()
  await expect(page.getByTestId('affected-SF04')).toContainText('<b onclick="window.pwned=1">bold</b>')
  await expect(page.locator('main').locator('img, b')).toHaveCount(0)
  expect(await page.evaluate(() => (window as unknown as { pwned?: number }).pwned)).toBeUndefined()
})

test('the laid-out report and an opened rule have no accessibility problems', async ({ page }) => {
  await fakeReport(page, NEW)
  await checkSample(page, 'loc_row_errors.csv')
  await panel(page).getByTestId('open-SF04').first().click()
  await expect(page.getByTestId('affected-SF04').locator('.insight').first()).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(violations).toEqual([])
})

// The screen reads the same text the backend writes, so every real report must be laid out.
for (const file of ALL_FILES) {
  test(`the real report is laid out, not shown as plain text: ${file}`, async ({ page }) => {
    await checkSample(page, file)
    await expect(panel(page).getByTestId('verdict-answer')).toBeVisible()
    await expect(panel(page).locator('.report-text')).toHaveCount(0)
  })
}
