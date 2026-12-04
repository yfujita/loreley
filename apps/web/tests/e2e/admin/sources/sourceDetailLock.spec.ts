// S2 のロック状態と DLG-5(ロック解放)の E2E(API はモック。admin-view 7 章・sources 1 章・E 5.8・6.3・6.5)。管理操作の安全性(確認・拒否・結果不明で再試行を出さない)・操作後の再取得を、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { releaseLockResponses } from '../../../support/admin/fixtures/jobs'
import { sourceDetails } from '../../../support/admin/fixtures/sources'
import type { ApiRouteKey, MockApiTable } from '../../../support/admin/mockApi'
import { CRAWL_JOBS, DETAIL, dialog, openDetail, snackbar } from './sourcesHelpers'

const RELEASE_LOCK: ApiRouteKey = 'DELETE /sources/demo-handbook/lock'

test.describe('S2 ロック状態と DLG-5 ロック解放', () => {
  async function openWithLock(
    page: Page,
    state: Parameters<typeof sourceDetails.withLock>[0],
    overrides: MockApiTable = {},
  ) {
    return openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.withLock(state)), ...overrides })
  }

  test('孤児ロック: warning の案内+「ロックを解放…」。確認チェックまで解放できない。released=true で閉じ、スナックバーと再取得', async ({
    page,
  }) => {
    const api = await openWithLock(page, 'orphan', {
      [DETAIL]: [
        jsonResponse(sourceDetails.withLock('orphan')),
        jsonResponse(sourceDetails.withLock('none')),
      ],
      [RELEASE_LOCK]: jsonResponse(releaseLockResponses.releasedOrphan()),
    })
    const card = page.getByTestId('s2-lock-card')
    await expect(card).toContainText('動いているジョブのないロックが残っています(孤児ロック)')

    await card.getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await expect(dlg.getByRole('heading', { name: 'ロックを解放しますか' })).toBeVisible()
    // 要確認・警告つき: 初期フォーカスは最初の入力(確認チェック)
    await expect(
      dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }),
    ).toBeFocused()
    const execute = dlg.getByRole('button', { name: 'ロックを解放' })
    await expect(execute).toBeDisabled()
    await expect(execute).toHaveAccessibleDescription('確認にチェックすると解放できます。')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()
    await execute.click()

    await expect(dlg).toBeHidden()
    await expect(snackbar(page)).toContainText('ロックを解放しました')
    await expect(card).toContainText('ロックはありません')
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
  })

  test('リース切れ: ジョブ ID・リース期限と、「失敗(ロック解放済み)」になる旨を出す', async ({
    page,
  }) => {
    await openWithLock(page, 'lease_expired')
    const card = page.getByTestId('s2-lock-card')
    await expect(card).toContainText('止まったジョブのロックが残っています')

    await card.getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await expect(dlg).toContainText('ジョブは「失敗(ロック解放済み)」になります')
    await expect(dlg).toContainText('リース期限(2026-11-22 10:03)を過ぎて止まっています')
  })

  test('リース切れで、ジョブの期限が読めない(lease_expires_at=null): 「期限を確認できません(期限切れ)」。日時を書かず、解放はできる', async ({
    page,
  }) => {
    await openDetail(page, { [DETAIL]: jsonResponse(sourceDetails.leaseExpiredWithoutExpiry()) })
    const card = page.getByTestId('s2-lock-card')

    await expect(card).toContainText('止まったジョブのロックが残っています')
    await expect(card).toContainText('リース期限: 期限を確認できません(期限切れ)')
    await expect(card.getByRole('button', { name: 'ロックを解放…' })).toBeEnabled()
  })

  test('released=false: 成功の文言にしない。閉じずに info のアラート。スナックバーなし。状態を再取得する', async ({
    page,
  }) => {
    const api = await openWithLock(page, 'orphan', {
      [RELEASE_LOCK]: jsonResponse(releaseLockResponses.notReleased()),
    })
    await page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

    await dlg.getByRole('button', { name: 'ロックを解放' }).click()

    await expect(dlg.getByRole('alert')).toContainText('解放するロックがありませんでした')
    await expect(dlg).toBeVisible()
    await expect(snackbar(page)).toHaveCount(0)
    await expect(dlg.getByRole('button', { name: 'ロックを解放' })).toHaveCount(0)
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
    await dlg.getByRole('button', { name: '閉じる' }).click()
    await expect(dlg).toBeHidden()
  })

  test('409 lock_in_use(リース期限内の実行中): 開いたまま理由と次の行動。解放はされない', async ({
    page,
  }) => {
    await openWithLock(page, 'lease_expired', {
      [RELEASE_LOCK]: lockRefusals.releaseInUseRunning(),
    })
    await page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

    await dlg.getByRole('button', { name: 'ロックを解放' }).click()

    await expect(dlg.getByRole('alert')).toContainText('解放できませんでした: ジョブが実行中です')
    await expect(dlg.getByRole('alert')).toBeFocused()
    await expect(snackbar(page)).toHaveCount(0)
  })

  for (const [name, response, title, link] of [
    [
      'held_delete(リース期限内の削除ジョブ)',
      lockRefusals.releaseInUseDelete(),
      '削除ジョブが実行中です',
      'ジョブを表示',
    ],
    [
      'just_acquired(取得直後)',
      lockRefusals.releaseInUseJustAcquired(),
      'ロックを取得した直後です',
      null,
    ],
    [
      'unknown(状態を読めない)',
      lockRefusals.releaseInUseUnknown(),
      'ロックの状態を確認できません',
      null,
    ],
  ] as const) {
    test(`409 lock_in_use(${name}): 開いたまま、理由を断定しすぎず、解放はされない`, async ({
      page,
    }) => {
      const api = await openWithLock(page, 'lease_expired', { [RELEASE_LOCK]: response })
      await page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }).click()
      const dlg = dialog(page, 'dlg-lock-release')
      await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

      await dlg.getByRole('button', { name: 'ロックを解放' }).click()

      await expect(dlg.getByRole('alert')).toContainText(`解放できませんでした: ${title}`)
      await expect(dlg.getByRole('alert').getByRole('link')).toHaveText(link === null ? [] : [link])
      await expect(dlg).toBeVisible()
      await expect(snackbar(page)).toHaveCount(0)
      expect(api.callCount(RELEASE_LOCK)).toBe(1)
    })
  }

  test('結果不明(通信断): 解放の再送を出さない', async ({ page }) => {
    const api = await openWithLock(page, 'orphan', { [RELEASE_LOCK]: networkErrorResponse() })
    await page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }).click()
    const dlg = dialog(page, 'dlg-lock-release')
    await dlg.getByRole('checkbox', { name: 'ジョブが動いていないことを確認しました' }).check()

    await dlg.getByRole('button', { name: 'ロックを解放' }).click()

    await expect(dlg.getByRole('alert')).toContainText('操作が実行されたか確認できません')
    await expect(dlg.getByRole('button', { name: 'ロックを解放' })).toHaveCount(0)
    expect(api.callCount(RELEASE_LOCK)).toBe(1)
  })

  test('操作後の再取得が 404 になると「見つかりません」を出し、前回のデータに基づく操作・状態タグ・ロック解放を残さない', async ({
    page,
  }) => {
    await openDetail(page, {
      [DETAIL]: [
        jsonResponse(sourceDetails.withLock('orphan')),
        apiErrorResponse(404, 'source_config_not_found'),
      ],
      [CRAWL_JOBS]: lockRefusals.orphan(),
    })
    await expect(page.getByTestId('s2-lock-card')).toContainText('孤児ロック')
    await expect(page.getByRole('heading', { level: 1 })).toContainText('成功')

    await page.getByRole('button', { name: 'クロール起動' }).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('button', { name: 'クロールを起動' }).click()
    await expect(dlg.getByRole('alert')).toBeVisible()
    await dlg.getByRole('button', { name: '閉じる' }).click()

    await expect(page.getByTestId('s2-state-notfound')).toBeVisible()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('demo-handbook')
    await expect(page.locator('.page-actions')).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'ロックを解放…' })).toHaveCount(0)
    await expect(page.getByTestId('s2-lock-card')).toHaveCount(0)
  })

  test('実行中のジョブが保持(held_crawl): 解放の入口はなく、取消の案内と「ジョブを表示」を出す', async ({
    page,
  }) => {
    await openWithLock(page, 'held_crawl')

    const card = page.getByTestId('s2-lock-card')
    await expect(card).toContainText('実行中のジョブのロックは解放できません')
    await expect(card.getByRole('link', { name: 'ジョブを表示' })).toBeVisible()
    await expect(card.getByRole('button', { name: 'ロックを解放…' })).toHaveCount(0)
  })

  test('DLG-1 が孤児ロックで拒否されると、S2 のロック状態を再取得して更新する(実態への追従)。「ロック状態を確認」を押すとダイアログが閉じる', async ({
    page,
  }) => {
    const api = await openDetail(page, {
      [DETAIL]: [
        jsonResponse(sourceDetails.normal()),
        jsonResponse(sourceDetails.withLock('orphan')),
      ],
      [CRAWL_JOBS]: lockRefusals.orphan(),
    })
    const lockCard = page.getByTestId('s2-lock-card')
    await expect(lockCard).toContainText('ロックはありません')

    await page.getByRole('button', { name: 'クロール起動' }).click()
    const dlg = dialog(page, 'dlg-crawl-start')
    await dlg.getByRole('button', { name: 'クロールを起動' }).click()

    await expect(dlg.getByRole('alert')).toContainText('動いているジョブのないロックが残っています')
    await expect(lockCard).toContainText('孤児ロック')
    await expect.poll(() => api.callCount(DETAIL)).toBe(2)
    await dlg.getByRole('link', { name: 'ロック状態を確認' }).click()
    await expect(dlg).toBeHidden()
  })
})
