// Section 9: the check results (design version D): groups, totals, filters, search, the second
// line of each rule, colours, and a rule that has nothing to check.
import AxeBuilder from '@axe-core/playwright'
import { readFileSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'
import { checkSample } from './helpers'

const FAILED_BG = 'rgb(252, 228, 225)'
const PASSED_BG = 'rgb(224, 243, 230)'
const GREY_BG = 'rgb(233, 237, 243)'
const group = (page: Page, name: string) => page.getByRole('button', { name: new RegExp(`^${name}`) })
const tab = (page: Page, name: RegExp | string) =>
  page.getByRole('group', { name: 'Show' }).getByRole('button', { name })
const note = (page: Page, id: string) => page.getByTestId(`rule-${id}`).locator('.rule-note')

test.describe('a file with errors', () => {
  test.beforeEach(async ({ page }) => {
    await checkSample(page, 'loc_row_errors.csv')
  })

  test('rules are in two groups, each with its failed and passed totals', async ({ page }) => {
    await expect(group(page, 'File checks')).toContainText('1 failed, 3 passed')
    await expect(group(page, 'Field checks')).toContainText('5 failed, 1 passed')
    const files = await page.getByTestId(/^rule-FL/).count()
    const fields = await page.getByTestId(/^rule-SF/).count()
    expect([files, fields]).toEqual([4, 6])
  })

  test('a group opens and closes', async ({ page }) => {
    const files = group(page, 'File checks')
    await expect(files).toHaveAttribute('aria-expanded', 'true')
    await files.click()
    await expect(files).toHaveAttribute('aria-expanded', 'false')
    await expect(page.getByTestId('rule-FL01')).toHaveCount(0)
    await expect(page.getByTestId('rule-SF04')).toBeVisible()
    await files.click()
    await expect(page.getByTestId('rule-FL01')).toBeVisible()
  })

  test('file checks show no counts, field checks show four', async ({ page }) => {
    await expect(page.getByTestId('rule-FL05').getByTestId('count-Failed')).toHaveCount(0)
    for (const name of ['Failed', 'Not run', 'Not applicable', 'Passed']) {
      await expect(page.getByTestId('rule-SF04').getByTestId(`count-${name}`)).toHaveCount(1)
    }
    // "Not applicable" is shown as N/A, with the four results explained by the "i".
    await expect(page.getByText('N/A', { exact: true }).first()).toBeVisible()
    await expect(page.getByText('Not applicable', { exact: true })).toHaveCount(0)
  })

  test('the second line: fields if it failed, a sentence if it passed, the message for file checks', async ({ page }) => {
    await expect(note(page, 'SF04')).toContainText('BuildingTIV, ContentsTIV, YearBuilt, OtherTIV')
    await expect(note(page, 'SF02')).toContainText('LocNumber, LocCurrency, LocPerilsCovered')
    await expect(note(page, 'FL01')).toHaveText('The file can be read')
    await expect(note(page, 'SF01')).toHaveText('All 6 required columns are in the file')
    await expect(note(page, 'FL05')).toContainText("Column 'BrokerNotes' is not an OED field")
  })

  test('the filters show the number of rules, and filter', async ({ page }) => {
    await expect(tab(page, /^All 10$/)).toHaveAttribute('aria-pressed', 'true')
    await expect(tab(page, /^Failed 6$/)).toBeVisible()
    await expect(tab(page, /^Passed 4$/)).toBeVisible()
    await expect(tab(page, /^Not run/)).toHaveCount(0) // no rule has that result
    await expect(tab(page, /^N\/A/)).toHaveCount(0)

    await tab(page, /^Failed/).click()
    await expect(page.getByTestId(/^rule-/)).toHaveCount(6)
    await expect(page.getByTestId('rule-FL01')).toHaveCount(0)
    // The totals count the whole group, whatever the filter.
    await expect(group(page, 'Field checks')).toContainText('5 failed, 1 passed')
    await tab(page, /^Passed/).click()
    await expect(page.getByTestId(/^rule-/)).toHaveCount(4)
    await expect(page.getByTestId('rule-SF04')).toHaveCount(0)
  })

  test('search finds a rule by ID, name or field, and says so when nothing matches', async ({ page }) => {
    const find = page.getByLabel('Find a rule or field')
    await find.fill('LocExpiryDate')
    await expect(page.getByTestId(/^rule-/)).toHaveCount(1)
    await expect(page.getByTestId('rule-SF08')).toBeVisible()
    await find.fill('duplicate')
    await expect(page.getByTestId('rule-FL04')).toBeVisible()
    await find.fill('sf05')
    await expect(page.getByTestId('rule-SF05')).toBeVisible()
    await find.fill('no such thing')
    await expect(page.getByText('No rule matches. Clear the search or choose All.')).toBeVisible()
  })

  test('Failed is red, Passed green, Not run grey, and every severity is the same colour', async ({ page }) => {
    await expect(page.getByTestId('rule-SF04').getByTestId('result').locator('.result')).toHaveCSS('background-color', FAILED_BG)
    await expect(page.getByTestId('rule-SF01').getByTestId('result').locator('.result')).toHaveCSS('background-color', PASSED_BG)
    const colours = new Set<string>()
    for (const id of ['FL01', 'FL05', 'SF01', 'SF04']) {
      colours.add(await page.getByTestId(`rule-${id}`).getByTestId('severity').evaluate((e) => getComputedStyle(e).color))
    }
    expect(colours.size).toBe(1)
  })

  test('opening a rule shows what it checks, then its rows; the Not run rows are grey', async ({ page }) => {
    await page.getByTestId('rule-SF05').click()
    const panel = page.getByTestId('affected-SF05')
    await expect(panel).toContainText('What it checks.')
    await expect(panel.locator('.result-text.not-run').first()).toHaveCSS('color', 'rgb(70, 79, 96)')
    await expect(panel.locator('.result-text.failed').first()).toHaveCSS('color', 'rgb(150, 32, 26)')
  })

  test('opening SF01 lists the required columns', async ({ page }) => {
    await page.getByTestId('rule-SF01').click()
    const text = await page.getByTestId('affected-SF01').getByText('Required columns.').locator('..').innerText()
    const columns = text.replace('Required columns.', '').split(',').map((c) => c.trim())
    expect(columns).toHaveLength(6)
    expect(columns).toContain('LocNumber')
  })

  test('has no accessibility problems with a rule open and a filter on', async ({ page }) => {
    await page.getByTestId('rule-SF04').click()
    await tab(page, /^Failed/).click()
    await expect(page.getByTestId('affected-SF04')).not.toContainText('Loading')
    await page.evaluate(() => document.fonts.ready)
    const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
    expect(violations).toEqual([])
  })
})

test('a file stopped at FL02: the Not run filter appears, and Not run is grey', async ({ page }) => {
  await checkSample(page, 'loc_fl02_header_only.csv')
  await expect(tab(page, /^Not run \d+$/)).toBeVisible()
  await expect(group(page, 'Field checks')).toContainText('not run')
  await expect(page.getByTestId('rule-SF04').getByTestId('result').locator('.result')).toHaveCSS('background-color', GREY_BG)
  await expect(note(page, 'SF04')).toContainText('Blocked by FL02 (Empty file)')
  await tab(page, /^Not run/).click()
  await expect(page.getByTestId('rule-SF04')).toBeVisible()
  await expect(page.getByTestId('rule-FL02')).toHaveCount(0)
})

test('a check skipped because the file was stopped leaves its counts empty but still says Not run', async ({ page }) => {
  await checkSample(page, 'loc_fl02_header_only.csv')
  const line = page.getByTestId('rule-SF04')
  await expect(line.getByTestId('result')).toHaveText('Not run')
  for (const name of ['Failed', 'Not run', 'N/A', 'Passed']) {
    await expect(line.getByTestId(`count-${name === 'N/A' ? 'Not applicable' : name}`)).toHaveText('')
  }
})

test('rows that did not run still show their counts', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await expect(page.getByTestId('rule-SF05').getByTestId('count-Not run')).toHaveText('4')
})

test('"Not run" stays on one line in the opened rule', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByTestId('rule-SF05').click()
  const cell = page.getByTestId('affected-SF05').locator('td.result-text.not-run').first()
  await expect(cell).toHaveCSS('white-space', 'nowrap')
  const lines = await cell.evaluate((e) => {
    const r = document.createRange()
    r.selectNodeContents(e)
    return new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size
  })
  expect(lines).toBe(1)
})

test('a failed file check shows its message, and "+N more" when there are several', async ({ page }) => {
  await page.route('**/api/oed-sets/*/check-results', async (route) => {
    const response = await route.fetch()
    const rules = await response.json()
    for (const rule of rules) {
      if (rule.rule_id === 'FL01') rule.messages = ['First problem.', 'Second problem.', 'Third problem.']
    }
    await route.fulfill({ response, json: rules })
  })
  await checkSample(page, 'loc_fl01_semicolon.csv')
  await expect(note(page, 'FL01')).toContainText('First problem.')
  await expect(note(page, 'FL01')).toContainText('+2 more')
  await expect(note(page, 'FL01')).not.toContainText('Second problem.')
})

test.describe('a rule with nothing to check', () => {
  // The clean file with its date columns removed: SF08 has nothing to check.
  const noDates = () => {
    const [header, ...rows] = readFileSync(new URL('../../testdata/loc_clean.csv', import.meta.url), 'utf-8')
      .trim()
      .split('\n')
      .map((line) => line.split(','))
    const keep = header.map((name, i) => (name.includes('Date') ? -1 : i)).filter((i) => i >= 0)
    return Buffer.from([header, ...rows].map((r) => keep.map((i) => r[i]).join(',')).join('\n') + '\n')
  }

  test.beforeEach(async ({ page }) => {
    await page.goto('/')
    await page.getByLabel('Upload Location CSV').setInputFiles({ name: 'loc_no_dates.csv', mimeType: 'text/csv', buffer: noDates() })
    await expect(page.getByTestId('file-name')).toHaveText('loc_no_dates.csv')
  })

  test('says so, in grey, with its own filter and a place in the group totals', async ({ page }) => {
    const line = page.getByTestId('rule-SF08')
    await expect(line.getByTestId('result')).toHaveText('N/A')
    await expect(line.getByTestId('result').locator('.result')).toHaveCSS('background-color', GREY_BG)
    await expect(line.getByTestId('result').locator('.result')).not.toHaveCSS('background-color', PASSED_BG)
    await expect(note(page, 'SF08')).toHaveText('Nothing to check in this file')
    await expect(group(page, 'Field checks')).toContainText('0 failed, 5 passed, 1 N/A')
    await expect(tab(page, /^N\/A 1$/)).toBeVisible()
    await tab(page, /^N\/A/).click()
    await expect(page.getByTestId(/^rule-/)).toHaveCount(1)
    await expect(page.getByTestId('rule-SF08')).toBeVisible()
  })

  test('has no accessibility problems', async ({ page }) => {
    await page.evaluate(() => document.fonts.ready)
    const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
    expect(violations).toEqual([])
  })
})
