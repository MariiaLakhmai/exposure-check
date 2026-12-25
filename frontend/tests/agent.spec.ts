// Section 10 on screen: the number warning, and a question the agent could not answer.
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { checkSample } from './helpers'

const report = (page: Page) => page.getByRole('region', { name: 'AI report' })
const questions = (page: Page) => page.getByRole('region', { name: 'Questions' })

async function ask(page: Page, question: string) {
  await page.getByLabel('Your question').fill(question)
  await page.getByRole('button', { name: 'Ask' }).click()
}

test('no warning when every number comes from the check results', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await expect(report(page)).toContainText('SF04 Wrong data type')
  await ask(page, 'Which rows fail SF04?')
  await expect(questions(page)).toContainText('Failed in rows: 5, 6, 7, 8.')
  await expect(page.getByRole('note')).toHaveCount(0)
})

test('warns about numbers that are not in the check results', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({
      json: { status: 'ready', report: '42 problems.', reason: '', unverified_numbers: ['42'] },
    }),
  )
  await page.route('**/api/oed-sets/*/questions', (route) =>
    route.fulfill({ json: { answer: '7 or 9.', unverified_numbers: ['7', '9'] } }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(report(page).getByRole('note')).toContainText('not in the check results')
  await expect(report(page).getByRole('note')).toContainText('42')
  await ask(page, 'How many?')
  await expect(questions(page).getByRole('note')).toContainText('7, 9')
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(violations).toEqual([])
})

test('warns when the report does not follow the required format', async ({ page }) => {
  await page.route('**/api/oed-sets/*/report', (route) =>
    route.fulfill({
      json: {
        status: 'ready',
        report: 'Just some text.',
        reason: '',
        format_problems: ["The heading 'Patterns' is missing."],
      },
    }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await expect(report(page).getByRole('note')).toContainText('does not follow the required format')
  await expect(report(page).getByRole('note')).toContainText("The heading 'Patterns' is missing.")
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(violations).toEqual([])
})

test('the report has the verdict, summary and patterns, and no format warning', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  for (const heading of ['Can this file be used for modelling?', 'Main root causes', 'Overall impact', 'Next steps', 'Patterns']) {
    await expect(report(page)).toContainText(heading)
  }
  await expect(report(page)).toContainText('Not yet')
  await expect(report(page).getByRole('note')).toHaveCount(0)
})

test('a question that could not be answered says why and stays in the box', async ({ page }) => {
  const reason = 'The question could not be answered. The usage limit is reached.'
  await page.route('**/api/oed-sets/*/questions', (route) =>
    route.fulfill({ status: 503, json: { detail: reason } }),
  )
  await checkSample(page, 'loc_row_errors.csv')
  await ask(page, 'Why?')
  await expect(questions(page).getByRole('alert')).toHaveText(reason)
  await expect(page.getByLabel('Your question')).toHaveValue('Why?')
})

test('shows the model under the report and under each answer', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await expect(report(page).getByText('Model: mock')).toBeVisible()
  await ask(page, 'Which rows fail SF04?')
  await ask(page, 'Which fields have the most errors?')
  await expect(questions(page).getByText('Model: mock')).toHaveCount(2)
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  expect(violations).toEqual([])
})
