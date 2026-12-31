// J2 ジョブ詳細の E2E(API はモック。jobs 1・2 章・E 5.6・6.3・6.5)。状態ごとの見え方と、失敗アラートの次の行動が画面に出ている操作と食い違わないことを確かめる。
import type { Page } from '@playwright/test'

import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import {
  deletion as deletionOf,
  jobDetail,
  jobDetails,
  jobList,
} from '../../../support/admin/fixtures/jobs'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceDetails, sourceList } from '../../../support/admin/fixtures/sources'
import { mockApi } from '../../../support/admin/mockApi'
import {
  LIST,
  SOURCE_KEY,
  actions,
  crawl,
  headerAction,
  jobDetailKey,
  openJob,
  withId,
} from './jobsHelpers'

const heading2 = (page: Page) => page.getByRole('heading', { level: 2 })

const RESUME_ADVICE =
  '途中から再開するには、データソースの「クロール起動」で再開を指定してください。'

test.describe('J2 ジョブ詳細: 状態ごとの見え方', () => {
  test('実行中: 状態タグ・データソースへのリンク・自動更新の表示・「更新」「取消」。概要・登録結果(集計の途中)・削除結果(待ち)', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 1000 })
    await openJob(page, 'job-run', crawl('job-run', jobDetails.running()), {
      'GET /sources/demo-handbook': jsonResponse(sourceDetails.normal()),
    })

    const h1 = page.getByRole('heading', { level: 1 })
    await expect(h1).toContainText('job-run')
    await expect(h1).toContainText('実行中')
    await expect(page.getByText('データソース demo-handbook のクロール')).toBeVisible()
    await expect(page.getByTestId('j2-auto-refresh')).toContainText(
      /自動更新 10 秒ごと · 最終更新 \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/,
    )
    await expect(actions(page).getByRole('button')).toHaveText(['更新', '取消'])
    await expect(heading2(page)).toHaveText(['概要', '登録結果', '削除結果'])

    const summary = page.getByTestId('j2-summary')
    await expect(summary).toContainText('種別')
    await expect(summary).toContainText('クロール')
    await expect(summary).toContainText('手動')
    await expect(summary).toContainText(/強制削除モード:\s*なし\s*\/\s*再書き込みモード:\s*なし/)
    await expect(summary).toContainText(/2026-11-22 10:00 \/ 2026-11-22 10:00 \/ —/)
    await expect(summary).toContainText('リース期限')
    await expect(summary).toContainText('2026-11-22 10:07')
    const registration = page.getByTestId('j2-registration')
    await expect(registration).toContainText('集計の途中')
    await expect(registration).toContainText('120')
    await expect(registration.getByText('新規 2 · 更新 12')).toBeVisible()
    await expect(page.getByTestId('j2-deletion')).toContainText(
      'クロールが完了すると、削除の判断の結果がここに表示されます。',
    )
    await page.getByText('データソース demo-handbook のクロール').getByRole('link').click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
  })

  test('成功: 操作なし・自動更新の表示なし。登録結果は確定。削除結果は削除完了+削除件数', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-ok',
      crawl('job-ok', {
        ...jobDetails.succeeded(),
        deletion: deletionOf({
          confirmation: 'confirmed',
          current: { ...deletionOf().current!, status: 'deleted', deleted_count: 3 },
        }),
      }),
    )

    await expect(page.getByRole('heading', { level: 1 })).toContainText('成功')
    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)
    await expect(page.getByTestId('j2-registration')).toContainText('確定')
    const deletion = page.getByTestId('j2-deletion')
    await expect(deletion).toContainText('削除完了')
    await expect(deletion).toContainText('削除件数')
    await expect(deletion).toContainText('3 件')
    await expect(page.locator('[data-testid^="j2-alert"]')).toHaveCount(0)
  })

  test('失敗(最新のジョブ): error のアラート(理由の見出し・詳細・次の行動)。「再実行」が主操作。取消・更新はない。設定を確認へのリンク', async ({
    page,
  }) => {
    await openJob(page, 'job-fail', crawl('job-fail', jobDetails.failedRerunnable()), {
      'GET /sources/demo-handbook': jsonResponse(sourceDetails.normal()),
    })

    await expect(page.getByRole('heading', { level: 1 })).toContainText('失敗')
    const alert = page.getByTestId('j2-alert-failed')
    await expect(alert).toContainText('設定が正しくありません')
    await expect(alert).toContainText('詳細: root: `/` で始まる絶対パスでない')
    await expect(alert).toContainText('設定を確認してください。')
    await expect(alert).toHaveAttribute('role', 'status')
    await expect(actions(page).getByRole('button')).toHaveText(['再実行'])
    await expect(headerAction(page, '再実行')).toBeEnabled()
    await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)
    await alert.getByRole('link', { name: '設定を確認' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook\/edit$/)
  })

  test('失敗(理由が未知のコード・詳細なし): 「失敗しました(コード)」。次の行動は出さない', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-fail',
      crawl('job-fail', {
        ...jobDetails.failedRerunnable(),
        failure_reason: 'brand_new_reason',
        failure_detail: null,
      }),
    )

    const alert = page.getByTestId('j2-alert-failed')
    await expect(alert).toContainText('失敗しました(brand_new_reason)')
    await expect(alert.locator('p')).toHaveCount(1)
  })

  test('失敗(より新しいジョブがある): 「再実行」は無効で、理由が aria-describedby で結ばれる', async ({
    page,
  }) => {
    await openJob(page, 'job-old', crawl('job-old', jobDetails.failedSuperseded()))

    const rerun = headerAction(page, '再実行')
    await expect(rerun).toBeDisabled()
    const reason =
      '新しいジョブがあるため再実行できません。データソースからクロールを起動してください。'
    await expect(page.getByText(reason)).toBeVisible()
    await expect(rerun).toHaveAccessibleDescription(reason)
  })

  test('失敗(データソースの設定がない=削除済み): 「再実行」を出さず、補足を出す', async ({
    page,
  }) => {
    await openJob(page, 'job-gone', crawl('job-gone', jobDetails.failedSourceMissing()))

    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-action-note')).toContainText(
      'データソースが登録されていないため、再実行できません。',
    )
  })

  test('リース切れ(ロック未解放): 「失敗(リース切れ)」+補足、warning のアラート、「ロックを解放…」が主操作、「再実行」は無効+理由。取消はない。ロック状態カード', async ({
    page,
  }) => {
    await openJob(page, 'job-stalled', crawl('job-stalled', jobDetails.stalledWithLeaseExpiry()))

    const h1 = page.getByRole('heading', { level: 1 })
    await expect(h1).toContainText('失敗(リース切れ)')
    await expect(page.getByText('ロック未解放 · データソース')).toBeVisible()
    const alert = page.getByTestId('j2-alert-stalled')
    await expect(alert).toContainText('このジョブは止まっています(リース切れ)')
    await expect(alert).toContainText('リース期限(2026-11-22 10:03)を過ぎても終了していません。')
    await expect(alert).toContainText(
      'ロックを解放すると、ジョブは「失敗(ロック解放済み)」になります。',
    )
    await expect(actions(page).getByRole('button')).toHaveText(['再実行', 'ロックを解放…'])
    await expect(headerAction(page, '再実行')).toBeDisabled()
    await expect(headerAction(page, '再実行')).toHaveAccessibleDescription(
      'ロックを解放すると再実行できます。',
    )
    await expect(headerAction(page, 'ロックを解放…')).toBeEnabled()
    await expect(page.getByRole('button', { name: '取消', exact: true })).toHaveCount(0)
    await expect(page.getByTestId('j2-summary')).toContainText('2026-11-22 10:03(期限切れ)')
    await expect(page.getByTestId('j2-lock')).toContainText(
      'ロックを保持しています。保存上のジョブの状態は「実行中」のままです。',
    )
    // 自動更新の対象ではない(止まっているため)
    await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)
  })

  test('stalled=true かつ lease_expires_at=null: 「期限を確認できません(期限切れ)」。アラートは日時を書かない', async ({
    page,
  }) => {
    await openJob(page, 'job-stalled', crawl('job-stalled', jobDetails.stalledWithoutLeaseExpiry()))

    await expect(page.getByTestId('j2-summary')).toContainText('期限を確認できません(期限切れ)')
    const alert = page.getByTestId('j2-alert-stalled')
    await expect(alert).toContainText('リース期限を過ぎても終了していません。')
    await expect(alert).not.toContainText('リース期限(')
  })

  test('ロック解放済み(失敗の理由が lock_released): 「失敗(ロック解放済み)」(枠線のみ)。info のアラート。「再実行」が主操作', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-released',
      crawl('job-released', {
        ...jobDetails.failedRerunnable(),
        failure_reason: 'lock_released',
        failure_detail: null,
      }),
    )

    await expect(page.getByRole('heading', { level: 1 })).toContainText('失敗(ロック解放済み)')
    const alert = page.getByTestId('j2-alert-lock-released')
    await expect(alert).toContainText(/^ロックを解放しました\(\d{4}-\d{2}-\d{2} \d{2}:\d{2}\)/)
    await expect(alert).toContainText(
      'ジョブは再起動されません。「再実行」でクロールを起動し直してください。',
    )
    await expect(alert).toContainText(RESUME_ADVICE)
    await expect(alert.getByRole('link', { name: 'データソースの詳細を確認' })).toHaveAttribute(
      'href',
      '/admin/sources/demo-handbook',
    )
    await expect(page.getByTestId('j2-alert-failed')).toHaveCount(0)
    await expect(headerAction(page, '再実行')).toBeEnabled()
    await expect(page.getByTestId('j2-lock')).toHaveCount(0)
  })

  test('警告(AF-8): 概要の上に「警告(N 件)」。日本語の見出し+詳細+コード。未知のコード・code が文字列でない要素も壊れない', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-warn',
      crawl('job-warn', {
        ...jobDetails.warnings(),
        warnings: [
          {
            code: 'invalid_external_id',
            count: 3,
            examples: [{ reason: 'invalid', external_id: 'dummy/file?.txt' }],
          },
          {
            code: 'enumerated_zero_after_nonzero',
            previous_job_id: 'job-prev',
            previous_enumerated_count: 120,
          },
          { code: 'brand_new_warning' },
          { code: 42 },
          { note: 'no code' },
        ],
      }),
      { 'GET /jobs/job-prev': jsonResponse(withId('job-prev', jobDetails.succeeded())) },
    )

    const warnings = page.getByTestId('j2-warnings')
    await expect(warnings.getByRole('heading', { level: 2 })).toHaveText('警告(5 件)')
    await expect(warnings).toContainText('識別子が不正な文書があります(3 件)')
    await expect(warnings).toContainText('例: dummy/file?.txt(切り詰めた表示)')
    await expect(warnings).toContainText('invalid_external_id')
    await expect(warnings).toContainText('列挙が 0 件でした(前回は 120 件)')
    await expect(warnings).toContainText(
      '取得元の設定とアクセスを確認してください。削除対象が最小件数以下の小さなデータソースでは、割合ルールで守られません。',
    )
    await expect(warnings).not.toContainText('共有のマウント')
    await expect(warnings.getByText('未知の警告')).toBeVisible()
    await expect(warnings.getByText('brand_new_warning', { exact: true })).toHaveCount(1)
    await expect(warnings.getByText('警告があります')).toHaveCount(2)
    // 警告は、概要の上(失敗アラートの下)
    await expect(heading2(page).first()).toHaveText('警告(5 件)')
    await warnings.getByRole('link', { name: '前回のジョブ job-prev' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs\/job-prev$/)
  })

  test('警告 secret_urls_excluded: 件数つきの見出し+詳細+コード。件数がなければ付けない。状態は成功のまま', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-warn',
      crawl('job-warn', {
        ...jobDetails.succeeded(),
        warnings: [{ code: 'secret_urls_excluded', count: 1234 }, { code: 'secret_urls_excluded' }],
      }),
    )

    const warnings = page.getByTestId('j2-warnings')
    const title = '認証値を含みうる URL を範囲外にしました'
    await expect(warnings.getByText(`${title}(1,234 件)`, { exact: true })).toBeVisible()
    await expect(warnings.getByText(title, { exact: true })).toBeVisible()
    await expect(warnings).toContainText(
      'token・password・signature などの名前のクエリを含む URL は、取得せず、索引にも登録していません。',
    )
    await expect(warnings).toContainText('該当の URL は記録されません。')
    await expect(warnings.getByText('secret_urls_excluded', { exact: true })).toHaveCount(2)
    await expect(warnings.getByText('未知の警告')).toHaveCount(0)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('成功')
  })

  test('警告 page_limit_reached: 上限つきの見出し+詳細+コード。値がなければ付けない。状態は成功のまま', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-warn',
      crawl('job-warn', {
        ...jobDetails.succeeded(),
        warnings: [
          { code: 'page_limit_reached', max_pages: 10000 },
          { code: 'page_limit_reached' },
        ],
      }),
    )

    const warnings = page.getByTestId('j2-warnings')
    await expect(
      warnings.getByText('ページ数の上限(10,000 ページ)に達したため、列挙を打ち切りました', {
        exact: true,
      }),
    ).toBeVisible()
    await expect(
      warnings.getByText('ページ数の上限に達したため、列挙を打ち切りました', { exact: true }),
    ).toBeVisible()
    await expect(warnings).toContainText(
      '期限(TTL)を過ぎると削除されることがあります。打ち切りはジョブの失敗ではありません。',
    )
    await expect(warnings.getByText('page_limit_reached', { exact: true })).toHaveCount(2)
    await expect(warnings.getByText('未知の警告')).toHaveCount(0)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('成功')
  })

  test('警告 enumeration_errors_skipped: 件数・分類ごとの内訳・例+コード。状態は成功のまま。375px で長いパスの例が横にはみ出さない', async ({
    page,
  }) => {
    const longPath = `docs/${'very_long_file_name'.repeat(20)}.md`
    await page.setViewportSize({ width: 375, height: 800 })
    await openJob(
      page,
      'job-warn',
      crawl('job-warn', {
        ...jobDetails.succeeded(),
        warnings: [
          {
            code: 'enumeration_errors_skipped',
            count: 23,
            reasons: [
              { reason: 'access_denied', count: 21 },
              { reason: 'unreachable', count: 2 },
            ],
            examples: [{ reason: 'access_denied', target: longPath }],
          },
        ],
      }),
    )

    const warnings = page.getByTestId('j2-warnings')
    await expect(
      warnings.getByText('読み取れずに飛ばした対象があります(23 件)', { exact: true }),
    ).toBeVisible()
    await expect(warnings).toContainText(
      '内訳: アクセス権がない・ログインが必要 21 件、接続できない・応答エラー 2 件。',
    )
    await expect(warnings).toContainText(`例: ${longPath}(アクセス権がない・ログインが必要)`)
    await expect(warnings.getByText('enumeration_errors_skipped', { exact: true })).toBeVisible()
    await expect(warnings.getByText('未知の警告')).toHaveCount(0)
    await expect(page.getByRole('heading', { level: 1 }).locator('.status-tag')).toHaveText('成功')
    await expectNoHorizontalOverflow(page)
    // カードがはみ出しを隠すと、ページの横スクロールには現れないので、段落の右端も確かめる。
    const detailRight = await warnings
      .locator('.warning-list__detail')
      .evaluate((el) => el.getBoundingClientRect().right)
    expect(detailRight).toBeLessThanOrEqual(375)
  })

  test('途中から再開したジョブ: 回数・再開元へのリンク・引き継いだ件数・登録結果の補足。320px で横にはみ出さない', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 320, height: 800 })
    const detail = jobDetails.resumed()
    const previousJobId = detail.resume!.resumed_from_job_id!
    await openJob(page, 'job-resumed', crawl('job-resumed', detail), {
      [jobDetailKey(previousJobId)]: jsonResponse(crawl(previousJobId, jobDetails.succeeded())),
    })

    const resume = page.getByTestId('j2-resume')
    await expect(resume).toContainText('途中から再開(3 回目の実行)')
    await expect(resume).toContainText(
      '引き継ぎ: 登録済み 41,230 件 / 未処理の文書 412 件 / 未探索の対象 1,890 件',
    )
    await expect(page.getByTestId('j2-registration')).toContainText(
      '中断の前に処理した文書を含む件数です。',
    )
    await expectNoHorizontalOverflow(page)

    await resume.getByRole('link', { name: previousJobId }).focus()
    await page.keyboard.press('Enter')
    await expect(page).toHaveURL(new RegExp(`/admin/jobs/${previousJobId}$`))
  })

  test('再開を指定して最初から開始したジョブ: 理由を出し、登録結果の補足は出さない', async ({
    page,
  }) => {
    await openJob(page, 'job-new', crawl('job-new', jobDetails.resumeFellBackToNew()))

    const resume = page.getByTestId('j2-resume')
    await expect(resume).toContainText('指定あり(最初から開始)')
    await expect(resume).toContainText('理由: 強制削除・再書き込みの指定が前回と違います')
    await expect(resume.getByRole('link')).toHaveCount(0)
    await expect(page.getByTestId('j2-registration')).not.toContainText(
      '中断の前に処理した文書を含む件数です。',
    )
  })

  test('警告のない成功したジョブには、警告カードを出さない', async ({ page }) => {
    await openJob(page, 'job-ok', crawl('job-ok', jobDetails.succeeded()))

    await expect(page.getByTestId('j2-summary')).toBeVisible()
    await expect(page.getByTestId('j2-warnings')).toHaveCount(0)
  })

  for (const { name, base, nextAction } of [
    {
      name: '再実行できる',
      base: jobDetails.failedRerunnable(),
      nextAction: '取得元の設定とアクセスを確認してから、再実行してください。',
    },
    {
      name: '再実行できない(より新しいジョブがある)',
      base: jobDetails.failedSuperseded(),
      nextAction: '取得元の設定とアクセスを確認してください。',
    },
  ]) {
    test(`失敗(enumeration_failed。${name}): 取得元の種類に依らない次の行動と「設定を確認」`, async ({
      page,
    }) => {
      const detail = 'HTTP 503: https://wiki.example/docs/broken'
      await openJob(
        page,
        'job-fail',
        crawl('job-fail', {
          ...base,
          failure_reason: 'enumeration_failed',
          failure_detail: detail,
        }),
        { 'GET /sources/demo-handbook': jsonResponse(sourceDetails.web()) },
      )

      const alert = page.getByTestId('j2-alert-failed')
      await expect(alert).toContainText('取得元の文書を列挙できませんでした')
      await expect(alert).toContainText(`詳細: ${detail}`)
      await expect(alert.getByText(nextAction, { exact: true })).toBeVisible()
      await expect(alert).not.toContainText('共有のマウント')
      await alert.getByRole('link', { name: '設定を確認' }).click()
      await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook\/edit$/)
      await expect(page.locator('#source-form-start-urls-0')).toBeVisible()
    })
  }

  test('登録結果: スキップ・原本サイズ超過・エラーの値は文書の確認(X1)へのリンク。確定前に終わったときは「途中までの値」', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-part',
      crawl('job-part', {
        ...jobDetails.failedRerunnable(),
        registration: {
          ...jobDetails.succeeded().registration!,
          partial: true,
          phase: 'incomplete',
        },
      }),
    )

    const registration = page.getByTestId('j2-registration')
    await expect(registration).toContainText('途中までの値')
    await expect(registration.getByRole('link', { name: '3', exact: true })).toHaveAttribute(
      'href',
      '/admin/documents?source=demo-handbook&tab=skipped',
    )
    await expect(registration.getByRole('link', { name: '1', exact: true })).toHaveAttribute(
      'href',
      '/admin/documents?source=demo-handbook&tab=oversize',
    )
    await expect(registration.getByRole('link', { name: '2', exact: true })).toHaveAttribute(
      'href',
      '/admin/documents?source=demo-handbook&tab=extract-failed',
    )
    await expect(registration.getByRole('link', { name: /文書を確認する/ })).toHaveAttribute(
      'href',
      '/admin/documents?source=demo-handbook',
    )
  })

  test('削除結果: 割合ルールで削除なし(理由・しきい値・割合・0 件・補足)', async ({ page }) => {
    await openJob(
      page,
      'job-ratio',
      crawl('job-ratio', {
        ...jobDetails.succeeded(),
        status: 'partially_succeeded',
        deletion: deletionOf({
          confirmation: 'confirmed',
          current: {
            ...deletionOf().current!,
            status: 'skipped_by_ratio',
            target_count: 45,
            denominator: 210,
            deleted_count: 0,
          },
        }),
      }),
    )

    const deletion = page.getByTestId('j2-deletion')
    await expect(deletion).toContainText('削除なし(割合ルール)')
    await expect(deletion).toContainText(
      '削除対象が割合のしきい値を超えたため、このクロールでは削除しませんでした。',
    )
    await expect(deletion).toContainText('20 %')
    await expect(deletion).toContainText('45 件 / 210 件(21.4 %)')
    await expect(deletion).toContainText('0 件')
    await expect(deletion).toContainText('承認・却下の操作はありません。')
  })

  test('削除結果: 削除なし(失敗)の理由。読み取りに失敗したときは取得できない旨(取得時刻は出さない)', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-del-failed',
      crawl('job-del-failed', {
        ...jobDetails.failedRerunnable(),
        deletion: deletionOf({
          confirmation: 'confirmed',
          current: { ...deletionOf().current!, status: 'failed', reason: 'outcome_failed' },
        }),
      }),
    )
    await expect(page.getByTestId('j2-deletion')).toContainText('削除なし(失敗)')
    await expect(page.getByTestId('j2-deletion')).toContainText(
      'クロールが失敗したため、削除は行われませんでした。',
    )

    await openJob(
      page,
      'job-del-unavailable',
      crawl('job-del-unavailable', {
        ...jobDetails.succeeded(),
        deletion: deletionOf({
          confirmation: 'confirmed',
          current_state: 'unavailable',
          current: null,
        }),
      }),
    )
    await expect(page.getByTestId('j2-deletion')).toContainText('削除結果を取得できませんでした')
    await expect(page.getByTestId('j2-deletion')).not.toContainText('取得時刻')
  })

  test('取消(終了通知の後)+削除結果が結果未確認: 「取消は、削除を止めていません」の info と、Crawler の記録・現在値(取得時刻つき)の併記', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-cancelled',
      crawl('job-cancelled', {
        ...jobDetails.cancelledAfterFinishNotice(),
        deletion: deletionOf({ confirmation: 'unconfirmed' }),
      }),
    )

    await expect(page.getByTestId('j2-alert-cancel-after-finish-notice')).toContainText(
      '取消は、削除を止めていません',
    )
    const deletion = page.getByTestId('j2-deletion')
    await expect(deletion).toContainText('削除の結果を確認できませんでした(結果未確認)')
    await expect(
      deletion.getByRole('rowheader', { name: 'Crawler の記録(確認結果の区分)' }),
    ).toBeVisible()
    await expect(deletion.getByRole('rowheader', { name: '削除結果の現在値' })).toBeVisible()
    await expect(deletion).toContainText('結果未確認')
    await expect(deletion).toContainText(/取得時刻 2026-11-22 10:06/)
    await expect(actions(page)).toHaveCount(0)
  })

  test('結果不明で現在値の記録がない: 現在値は「—」。取得時刻は出さない', async ({ page }) => {
    await openJob(
      page,
      'job-unknown',
      crawl('job-unknown', {
        ...jobDetails.succeeded(),
        deletion: deletionOf({
          confirmation: 'unknown',
          current_state: 'not_found',
          current: null,
        }),
      }),
    )

    const deletion = page.getByTestId('j2-deletion')
    await expect(deletion).toContainText('削除の結果を確認できませんでした(結果不明)')
    await expect(deletion).toContainText('削除結果の記録が見つかりません')
    await expect(deletion).not.toContainText('取得時刻')
  })

  test('ソース削除ジョブ(失敗): 登録結果・削除結果のカードなし。「削除を再実行」が主操作。error のアラート', async ({
    page,
  }) => {
    await openJob(page, 'job-del', jobDetails.sourceDeleteFailed(), {
      [SOURCE_KEY]: jsonResponse(sourceDetails.deletingFailed('job-del')),
    })

    await expect(page.getByText('データソース demo-handbook のソース削除')).toBeVisible()
    await expect(heading2(page)).toHaveText(['概要'])
    await expect(page.getByTestId('j2-alert-failed')).toContainText('削除を完了できませんでした')
    await expect(page.getByTestId('j2-alert-failed')).toContainText(
      '「削除を再実行」で再開してください。ソース削除ジョブは取消できません。',
    )
    await expect(actions(page).getByRole('button')).toHaveText(['削除を再実行'])
    await expect(page.getByTestId('j2-summary')).not.toContainText('起動時の指定')
  })

  test('ソース削除ジョブ(実行中): 取消は出さず、取消できない旨の補足。更新は出す', async ({
    page,
  }) => {
    await openJob(page, 'job-del', { ...jobDetails.sourceDelete(), job_id: 'job-del' })

    await expect(page.getByTestId('j2-action-note')).toContainText(
      'ソース削除ジョブは取消できません。完了を待ってください。',
    )
    await expect(actions(page).getByRole('button')).toHaveText(['更新'])
  })

  test('status=null: タグ・操作を出さない。読めない件数は「—」(取得できません)。partial が読めないので確定・途中のタグも出さない', async ({
    page,
  }) => {
    await openJob(page, 'job-null', crawl('job-null', jobDetails.statusNull()))

    await expect(page.getByRole('heading', { level: 1 }).locator('.status-tag')).toHaveCount(0)
    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-action-note')).toContainText('操作を表示しません')
    const registration = page.getByTestId('j2-registration')
    await expect(registration).toContainText('取得できません')
    await expect(registration.locator('.v-chip')).toHaveCount(0)
  })

  test('stalled・rerunnable・latest_for_source が取得できない: 取消・再実行を出さず、確認できない旨を補足に出す', async ({
    page,
  }) => {
    await openJob(page, 'job-flags', crawl('job-flags', jobDetails.flagsUnavailable()))

    await expect(actions(page)).toHaveCount(0)
    await expect(page.getByTestId('j2-action-note')).toHaveText([
      'リース切れかどうかを確認できないため、取消・再実行を表示しません。',
      'データソースの最新のジョブかどうかを確認できないため、再実行を表示しません。',
    ])
  })

  test('見つかりません(404 job_not_found): 「ジョブが見つかりません」+一覧へ戻る。見出しの識別子だけ。操作なし', async ({
    page,
  }) => {
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      'GET /jobs/job-gone': apiErrorResponse(404, 'job_not_found'),
      [LIST]: jsonResponse(jobList.normal()),
      'GET /sources': jsonResponse(sourceList.normal()),
    })
    await page.goto('jobs/job-gone')

    await expect(page.getByTestId('j2-state-notfound')).toContainText('ジョブが見つかりません')
    await expect(page.getByTestId('j2-state-notfound')).toContainText(
      'ジョブ ID job-gone の記録はありません。一覧で確認してください。',
    )
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('job-gone')
    await expect(actions(page)).toHaveCount(0)
    await page.getByRole('link', { name: 'ジョブ一覧へ戻る' }).click()
    await expect(page).toHaveURL(/\/admin\/jobs$/)
  })

  test('取得失敗: エラーブロック+再試行', async ({ page }) => {
    const key = jobDetailKey('job-err')
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      // 500 `internal_error` は再試行できない(retryable=false)ので、1 回で失敗する
      [key]: [
        apiErrorResponse(500, 'internal_error'),
        jsonResponse(crawl('job-err', jobDetails.failedRerunnable())),
      ],
    })
    await page.goto('jobs/job-err')
    await expect(page.getByTestId('j2-state-error')).toContainText('ジョブの詳細を取得できません')
    await expect(page.getByTestId('j2-state-error')).toContainText(
      'code: internal_error / HTTP 500',
    )
    await expect(actions(page)).toHaveCount(0)

    await page.getByRole('button', { name: '再試行' }).click()

    await expect(page.getByTestId('j2-summary')).toBeVisible()
    await expect(page.getByTestId('j2-state-error')).toHaveCount(0)
  })
})

test.describe('J2: 失敗アラートの次の行動は、画面に出ている操作と食い違わない', () => {
  test('より新しいジョブがある(「再実行」は無効): 理由の見出し・詳細は出すが、「しばらくしてから再実行してください」は案内しない', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-old',
      crawl('job-old', {
        ...jobDetails.failedSuperseded(),
        failure_reason: 'indexer_unavailable',
        failure_detail: 'indexer 503',
      }),
    )

    await expect(headerAction(page, '再実行')).toBeDisabled()
    await expect(page.getByText('新しいジョブがあるため再実行できません。')).toBeVisible()
    const alert = page.getByTestId('j2-alert-failed')
    await expect(alert).toContainText('詳細: indexer 503')
    await expect(alert).not.toContainText('再実行')
  })

  test('再実行できる(最新のジョブ): 同じ理由で、再実行と途中からの再開を案内し、データソースへ移れる', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-fail',
      crawl('job-fail', {
        ...jobDetails.failedRerunnable(),
        failure_reason: 'indexer_unavailable',
      }),
      { 'GET /sources/demo-handbook': jsonResponse(sourceDetails.normal()) },
    )

    await expect(headerAction(page, '再実行')).toBeEnabled()
    const alert = page.getByTestId('j2-alert-failed')
    await expect(alert).toContainText('しばらくしてから再実行してください。')
    await expect(alert).toContainText(RESUME_ADVICE)
    await alert.getByRole('link', { name: 'データソースの詳細を確認' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
  })

  for (const [name, base] of [
    ['データソースがない(source_missing)', jobDetails.failedSourceMissing()],
    [
      'データソースが削除中(source_deleting)',
      jobDetail({ status: 'failed', rerunnable: false, rerun_blocked_reason: 'source_deleting' }),
    ],
  ] as const) {
    test(`${name}: 「再実行」を出さない。アラートも再実行を案内しない(設定へのリンクは残る)`, async ({
      page,
    }) => {
      await openJob(
        page,
        'job-gone',
        crawl('job-gone', { ...base, failure_reason: 'config_invalid' }),
      )

      await expect(actions(page)).toHaveCount(0)
      const alert = page.getByTestId('j2-alert-failed')
      await expect(alert).toContainText('設定を確認してください。')
      await expect(alert.getByRole('link', { name: '設定を確認' })).toBeVisible()
      await expect(alert).not.toContainText('再実行')
    })
  }

  test('リース切れ: ロック解放後の再実行を約束しない。解放済み(再実行できない状態)も「再実行」を案内しない', async ({
    page,
  }) => {
    await openJob(page, 'job-stalled', crawl('job-stalled', jobDetails.stalledWithLeaseExpiry()))
    await expect(page.getByTestId('j2-alert-stalled')).not.toContainText('再実行')
  })

  test('ロック解放済みで、より新しいジョブがある: 「再実行でクロールを起動し直して」を案内しない', async ({
    page,
  }) => {
    await openJob(
      page,
      'job-released',
      crawl('job-released', { ...jobDetails.failedSuperseded(), failure_reason: 'lock_released' }),
    )

    const alert = page.getByTestId('j2-alert-lock-released')
    await expect(alert).toContainText('ジョブは再起動されません。')
    await expect(alert).not.toContainText('再実行')
  })
})
