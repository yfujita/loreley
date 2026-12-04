import { describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

import type { ActionSpec } from '@/admin/lib/actions'

import { runComposable } from '../../../tests/support/admin/composableTesting'
import { useActionMenu } from './useActionMenu'

function action(id: string, disabledReason: string | null = null): ActionSpec {
  return { id, label: id, visible: true, disabledReason, level: 'confirm-typed' }
}

async function mountMenu(actions: ActionSpec[], notify: (id: string) => void) {
  const { result } = await runComposable(() => useActionMenu(ref(actions), notify))
  return result
}

describe('useActionMenu(「⋮」メニューの項目の選択)', () => {
  it('項目を選ぶと、メニューを閉じ、「⋮」にフォーカスを置いてから通知する', async () => {
    const order: string[] = []
    const button = document.createElement('button')
    button.focus = () => order.push('focus')
    const menu = await mountMenu([action('delete')], (id) => order.push(`notify:${id}`))
    menu.menuButton.value = { $el: button }
    menu.menuOpen.value = true

    await menu.onMenuAction('delete')

    expect(menu.menuOpen.value).toBe(false)
    expect(order).toEqual(['focus', 'notify:delete'])
  })

  it('無効の項目は、メニューも閉じず、通知もしない(スタイルの pointer-events に頼らない)', async () => {
    const notify = vi.fn()
    const menu = await mountMenu([action('delete', '削除中のため削除できません')], notify)
    menu.menuOpen.value = true

    await menu.onMenuAction('delete')

    expect(menu.menuOpen.value).toBe(true)
    expect(notify).not.toHaveBeenCalled()
  })
})
