import { describe, expect, it } from 'vitest'
import { effectScope, nextTick, ref } from 'vue'

import { conditionsKey, useConditionNotice } from './useConditionNotice'

describe('conditionsKey', () => {
  it('正規の形の URL が同じ条件は、同じ文字列', () => {
    expect(conditionsKey({ keyword: '経費', sourceIds: ['b', 'a', 'a'], page: 1 })).toBe(
      conditionsKey({ keyword: '経費', sourceIds: ['a', 'b'], page: 1 }),
    )
  })

  it('ページが違えば、違う文字列', () => {
    expect(conditionsKey({ keyword: '経費', sourceIds: [], page: 1 })).not.toBe(
      conditionsKey({ keyword: '経費', sourceIds: [], page: 2 }),
    )
  })
})

describe('useConditionNotice', () => {
  function setup(initialKey: string) {
    const currentKey = ref(initialKey)
    const notice = effectScope().run(() => useConditionNotice<string>(currentKey))
    if (notice === undefined) throw new Error('no notice')
    return { currentKey, notice }
  }

  it('置き換え先の条件に切り替わったら出す', async () => {
    const { currentKey, notice } = setup('before')

    notice.showFor('after', '案内')
    expect(notice.content.value).toBeNull()

    currentKey.value = 'after'
    await nextTick()
    expect(notice.content.value).toBe('案内')
  })

  it('条件が変わったら消し、同じ条件に戻っても出し直さない', async () => {
    const { currentKey, notice } = setup('a')
    notice.showFor('a', '案内')

    currentKey.value = 'b'
    await nextTick()
    currentKey.value = 'a'
    await nextTick()

    expect(notice.content.value).toBeNull()
  })

  it('置き換え先に届く前に別の条件になったら、捨てる', async () => {
    const { currentKey, notice } = setup('before')
    notice.showFor('after', '案内')

    currentKey.value = 'other'
    await nextTick()
    currentKey.value = 'after'
    await nextTick()

    expect(notice.content.value).toBeNull()
  })
})
