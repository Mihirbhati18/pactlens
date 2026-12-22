import { expect, test } from 'vitest'
import { mark, unwrap } from './DealPage'

test('a quote is found across line breaks and special characters', () => {
  const parts = mark('Pay INR 75,000 (fixed)\nper year. End.', ['INR 75,000 (fixed) per year'])
  expect(parts).toEqual([
    { text: 'Pay ', marked: false },
    { text: 'INR 75,000 (fixed)\nper year', marked: true },
    { text: '. End.', marked: false },
  ])
})

test('text without a matching quote is left alone', () => {
  expect(mark('Hello', ['missing'])).toEqual([{ text: 'Hello', marked: false }])
  expect(mark('Hello', [])).toEqual([{ text: 'Hello', marked: false }])
})

test('wrapped lines are joined and headings are kept', () => {
  const long = 'a'.repeat(61)
  expect(unwrap(`1. Fee\n${long}\nend.\n2. Next`)).toBe(`1. Fee\n${long} end.\n2. Next`)
})
