// Section 9: the user asks about the results; the agent answers (a mock until step 4).
import { expect, test } from '@playwright/test'
import { checkSample } from './helpers'

test('a question gets an answer', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  const box = page.getByRole('region', { name: 'Questions' })
  await expect(box.getByRole('button', { name: 'Ask' })).toBeDisabled()
  await box.getByLabel('Your question').fill('Which fields have the most errors?')
  await box.getByRole('button', { name: 'Ask' }).click()
  await expect(box.getByRole('listitem')).toContainText('Which fields have the most errors?')
  await expect(box.getByRole('listitem')).toContainText('MOCK ANSWER.')
  await expect(box.getByLabel('Your question')).toHaveValue('')
})

test('choosing another file clears the earlier questions', async ({ page }) => {
  await checkSample(page, 'loc_row_errors.csv')
  await page.getByLabel('Your question').fill('Why?')
  await page.getByRole('button', { name: 'Ask' }).click()
  await expect(page.getByText('MOCK ANSWER.')).toBeVisible()
  await page.getByLabel('Sample file').selectOption('loc_clean.csv')
  await page.getByRole('button', { name: 'Check sample' }).click()
  await expect(page.getByTestId('file-name')).toHaveText('loc_clean.csv')
  await expect(page.getByText('MOCK ANSWER.')).toHaveCount(0)
})
