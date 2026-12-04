// CI 検証用(マージしない): 1 回目は失敗し、リトライで成功する(flaky)。
import { expect, test } from '@playwright/test'

test('CI 検証: 1 回目は失敗してリトライで成功する', () => {
  expect(test.info().retry).toBeGreaterThan(0)
})
