// Reads the expected results from testdata/answer_key.md, so the tests never retype them.
import { readdirSync, readFileSync } from 'node:fs'
import { expect, type Page } from '@playwright/test'

const TESTDATA = new URL('../../testdata/', import.meta.url)
export const ANSWER_KEY = readFileSync(new URL('answer_key.md', TESTDATA), 'utf-8')
export const ALL_FILES = readdirSync(TESTDATA)
  .filter((name) => name.endsWith('.csv'))
  .sort()

/** [rule ID, name] from the Defect column in section 3 of the requirements. */
export const RULE_NAMES = [
  ...readFileSync(new URL('../docs/requirements/F3-slice1.md', TESTDATA), 'utf-8')
    .split('## 3. Rules in this slice')[1]
    .split('\n## ')[0]
    .matchAll(/^\| ((?:FL|SF)\w+) \| ([^|]+?) \|/gm),
].map((m) => [m[1], m[2]])

export interface Expected {
  ruleId: string
  result: 'Passed' | 'Failed' | 'Not run'
  failedRows: number[]
  failedLines: number[]
  failedField: string
  blockedBy: string
  blockedRows: number[]
  blockedField: string
}

const numbers = (text = '') => (text.match(/\d+/g) ?? []).map(Number)

function parse(ruleId: string, text: string): Expected {
  const blocked = text.match(/Not run \((\w+)\)(?: on rows ([\d, ]+))?(?: for (\w+))?/)
  return {
    ruleId,
    result: text.startsWith('Failed') ? 'Failed' : blocked ? 'Not run' : 'Passed',
    failedRows: numbers(text.match(/^Failed: rows ([\d, ]+)/)?.[1]),
    failedLines: numbers(text.match(/malformed rows, lines (.+)$/)?.[1]),
    failedField: text.match(/^Failed: (?:column )?([A-Za-z]+)$/)?.[1] ?? '',
    blockedBy: blocked?.[1] ?? '',
    blockedRows: numbers(blocked?.[2]),
    blockedField: blocked?.[3] ?? '',
  }
}

export function expectedFor(file: string): Expected[] {
  const section = ANSWER_KEY.split('## Expected result of every rule, by file')[1]
  const block = section.split('\n### ').find((b) => b.startsWith(`${file}\n`))
  if (!block) throw new Error(`${file} is not in the answer key`)
  return [...block.matchAll(/^\| ([FS][LF]\w+) \| (.+) \|$/gm)].map((m) => parse(m[1], m[2]))
}

export async function checkSample(page: Page, file: string) {
  await page.goto('/')
  await page.getByLabel('Sample file').selectOption(file)
  await page.getByRole('button', { name: 'Check sample' }).click()
  await expect(page.getByTestId('file-name')).toHaveText(file)
}
