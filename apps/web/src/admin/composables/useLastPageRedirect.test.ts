import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { defineComponent, ref } from 'vue'

import { mountInLayout } from '../../../tests/support/admin/mount'

import { lastPageOf, useLastPageRedirect } from './useLastPageRedirect'

describe('lastPageOf', () => {
  it.each([
    { itemsLength: 0, itemsPerPage: 25, expected: 1 },
    { itemsLength: 1, itemsPerPage: 25, expected: 1 },
    { itemsLength: 25, itemsPerPage: 25, expected: 1 },
    { itemsLength: 26, itemsPerPage: 25, expected: 2 },
    { itemsLength: 50, itemsPerPage: 25, expected: 2 },
    { itemsLength: 60, itemsPerPage: 25, expected: 3 },
    { itemsLength: 10_000, itemsPerPage: 25, expected: 400 },
  ])(
    '$itemsLength 件・$itemsPerPage 件ずつ → $expected',
    ({ itemsLength, itemsPerPage, expected }) => {
      expect(lastPageOf(itemsLength, itemsPerPage)).toBe(expected)
    },
  )
})

describe('useLastPageRedirect', () => {
  async function mountRedirect(initialItemsLength: number | null, initialPage: number) {
    const settledItemsLength = ref(initialItemsLength)
    const page = ref(initialPage)
    const replacePage = vi.fn(() => Promise.resolve())
    const host = defineComponent({
      setup() {
        useLastPageRedirect({
          settledItemsLength,
          page,
          itemsPerPage: ref(25),
          replacePage,
        })
        return () => null
      },
    })
    await mountInLayout(host)
    return { settledItemsLength, replacePage }
  }

  it('確定した件数がない(null)間は、範囲外に見える page でも直さない。確定したら直す', async () => {
    const { settledItemsLength, replacePage } = await mountRedirect(null, 9)
    await flushPromises()
    expect(replacePage).not.toHaveBeenCalled()

    settledItemsLength.value = 60
    await flushPromises()
    expect(replacePage).toHaveBeenCalledExactlyOnceWith(3)
  })

  it('page が範囲内なら直さない', async () => {
    const { replacePage } = await mountRedirect(60, 3)
    await flushPromises()

    expect(replacePage).not.toHaveBeenCalled()
  })
})
