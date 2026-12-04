// CI 検証用(マージしない): 意図的に失敗する(リトライしても失敗する)。
import { expect, test } from '@playwright/test'

test('CI 検証: 意図的に失敗する', () => {
  expect(1 + 1).toBe(3)
})
