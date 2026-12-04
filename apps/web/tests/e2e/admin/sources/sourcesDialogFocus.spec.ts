// ダイアログのフォーカス(閉じ込め・復帰)と閉じ方の E2E(API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。実ブラウザで確かめる。
import { lockRefusals } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { CRAWL_JOBS, crawlButton, dialog, openSources, rowMenuButton } from './sourcesHelpers'

test.describe('ダイアログのフォーカスと閉じ方(実ブラウザ。FMOD-U-5・DS 4.8)', () => {
  test('要確認・標準: 初期フォーカスは見出し。Tab はダイアログの中で巡回する。Esc で閉じ、開いたボタンへ戻る', async ({
    page,
  }) => {
    await openSources(page)
    await crawlButton(page).focus()
    await page.keyboard.press('Enter')
    const dlg = dialog(page, 'dlg-crawl-start')

    await expect(dlg.getByRole('heading', { name: 'クロールを起動' })).toBeFocused()
    // フォーカスはダイアログの外へ出ない(ボタンが十分な数あるので、20 回 Tab しても背面に出ない)
    for (let i = 0; i < 20; i++) {
      await page.keyboard.press('Tab')
      expect(await dlg.evaluate((element) => element.contains(document.activeElement))).toBe(true)
    }
    await page.keyboard.press('Escape')

    await expect(dlg).toBeHidden()
    await expect(crawlButton(page)).toBeFocused()
  })

  test('要確認・警告つき: 初期フォーカスは最初の入力。Esc・背面クリックでは閉じない。キャンセルで閉じて、開いたボタンへ戻る', async ({
    page,
  }) => {
    await openSources(page)
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()

    await dlg.getByRole('checkbox', { name: /強制削除モード/ }).focus()
    await page.keyboard.press('Escape')
    await expect(dlg).toBeVisible()
    await page.mouse.click(5, 5)
    await expect(dlg).toBeVisible()

    await dlg.getByRole('button', { name: 'キャンセル' }).click()
    await expect(dlg).toBeHidden()
    await expect(crawlButton(page)).toBeFocused()
  })

  test('画面より背の高いダイアログ(両方のオプション+拒否のアラート)は本文だけがスクロールし、操作ボタンは常に見える', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 560 })
    await openSources(page, { [CRAWL_JOBS]: lockRefusals.heldCrawl() })
    await crawlButton(page).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('checkbox', { name: /強制削除モード/ }).check()
    await dlg.getByRole('checkbox', { name: /再書き込みモード/ }).check()
    await dlg
      .getByRole('checkbox', { name: '割合ルールを無視して削除されることを理解しました' })
      .check()
    await dlg.getByRole('checkbox', { name: '上記を確認しました' }).check()
    await expect(dlg.getByRole('button', { name: 'キャンセル' })).toBeInViewport()

    await dlg.getByRole('button', { name: '強制削除・再書き込みモードで起動' }).click()

    await expect(dlg.getByRole('alert')).toBeVisible()
    await expect(dlg.getByRole('button', { name: '閉じる' })).toBeInViewport()
    await expect(dlg.getByRole('heading', { name: 'クロールを起動' })).toBeInViewport()
  })

  test('「⋮」のメニューはキーボードで操作できる(Enter で開く・↓ で項目・Esc で「⋮」へ戻る)。aria-haspopup=menu。空の role=alert を出さない', async ({
    page,
  }) => {
    await openSources(page)
    const menuButton = rowMenuButton(page)
    await expect(menuButton).toHaveAttribute('aria-haspopup', 'menu')

    const menuItem = (name: string) => page.locator('.v-list-item', { hasText: name })
    /**
     * 矢印キーで「削除…」へ移る。開く遷移の途中のキーは取りこぼされることがあるので、フォーカスが「削除…」に
     * 着くまで、条件を満たすたびに ↓ を押し直す(項目は「編集」「削除…」の 2 つ。開いた直後の位置に依存しない)。
     */
    const moveToDelete = async () => {
      const focusedText = () => page.locator('.v-list-item:focus').allTextContents()
      await expect
        .poll(async () => {
          const texts = await focusedText()
          if (texts.some((text) => text.includes('削除…'))) return 'delete'
          await page.keyboard.press('ArrowDown')
          return 'moving'
        })
        .toBe('delete')
    }
    await menuButton.focus()
    await page.keyboard.press('Enter')
    await expect(menuItem('削除…')).toBeVisible()
    await moveToDelete()
    await page.keyboard.press('Escape')
    await expect(menuButton).toBeFocused()

    // キーボードだけで削除を開く
    await page.keyboard.press('Enter')
    await expect(menuItem('削除…')).toBeVisible()
    await moveToDelete()
    await page.keyboard.press('Enter')
    const dlg = dialog(page, 'dlg-source-delete')
    await expect(dlg.getByRole('textbox')).toBeFocused()
    // Vuetify の入力欄の詳細領域(空の role=alert)は出さない(`hide-details`)。失敗のアラートだけが role=alert
    await expect(dlg.getByRole('alert')).toHaveCount(0)
  })

  test('「⋮」のメニューから開いた DLG-2: 初期フォーカスは入力欄。キャンセルで「⋮」のボタンへ戻る', async ({
    page,
  }) => {
    await openSources(page)
    await rowMenuButton(page).click()
    await page.getByText('削除…').click()
    const dlg = dialog(page, 'dlg-source-delete')

    await expect(dlg.getByRole('textbox')).toBeFocused()
    await page.keyboard.press('Escape')
    await expect(dlg).toBeVisible() // persistent
    await dlg.getByRole('button', { name: 'キャンセル' }).click()

    await expect(dlg).toBeHidden()
    await expect(rowMenuButton(page)).toBeFocused()
  })
})
