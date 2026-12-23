import { expect, test } from 'vitest'
import { parse, percent, rupees, TERMS } from './units'

test('text becomes exact whole units', () => {
  expect(parse('10,00,000', 2)).toBe(100000000)
  expect(parse('₹ 9,00,000.5', 2)).toBe(90000050)
  expect(parse('99.95', 2)).toBe(9995)
  expect(parse('5.10', 2)).toBe(510)
  expect(parse('30', 0)).toBe(30)
  expect(parse('30.0', 0)).toBe(30)
})

test('unclear numbers are refused, not guessed', () => {
  for (const text of ['', 'ten', '-5', '1e5', '1.2.3', '99.999', '99999999999999999'])
    expect(parse(text, 2)).toBeNull()
  expect(parse('30.5', 0)).toBeNull()
})

test('values are shown the Indian way', () => {
  expect(rupees(106725000)).toBe('₹10,67,250')
  expect(rupees(-7500050)).toBe('−₹75,000.50')
  expect([0, 500, 9995, 1050].map(percent)).toEqual(['0%', '5%', '99.95%', '10.5%'])
  expect(TERMS.extra.show(0)).toBe('None')
})
