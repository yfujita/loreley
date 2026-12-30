// 実バックエンドのスモークテスト用の `test`。モック E2E の e2eTest.ts(未モックの API の検出)は使わない。
//
// - page: ページの未捕捉の例外(`pageerror`)を集め、テストの終わりに 0 件であることを確かめる。
//   console の error は見ない(存在しない ID の 404 など、正常な画面でも出るため)。
// - realBackend: スクリプトが渡した実行環境(接続先・文書の置き場所・cron のタイムゾーン。worker で 1 つ)。
// - adminApi: 準備と期待値の取得に使う Admin API(worker で 1 つ。web 経由。管理者のセッションは auth.setup.ts が保存する)。
// - guest: 組み込みの guest の設定を変える口。テストの後で、テストの前の設定に戻す。
// - crawledSource: 文書一覧の全タブに行ができる文書を置いて登録・クロールした、共有のデータソース(worker で 1 回。
//   使うテストが最初に要求したときに作る)。クロールは Job Runner が直列に実行して時間がかかるので、
//   ジョブ詳細・文書一覧・タイムゾーンのテストで共有する。共有するテストは、このデータソースを変更しない。
import { test as base, expect } from '@playwright/test'

import type { UpdateUserBody } from '@/admin/api'

import {
  adminApiBaseUrl,
  createAdminApi,
  fileSystemSourceBody,
  POLL_INTERVALS_MS,
  RARELY_FIRING_CRON,
  READ_LAG_TIMEOUT_MS,
  type AdminApi,
} from './adminApi'
import { createSourceDirectory } from './documentsDir'
import { readRealBackendEnvironment, type RealBackendEnvironment } from './environment'
import { uniqueSourceId } from './ids'
import { CRAWLED_SOURCE_DOCUMENTS, CRAWLED_SOURCE_EXPECTED } from './seedDocuments'
import { ADMIN_STORAGE_STATE } from './session'

export { expect } from '@playwright/test'

const GUEST_USERNAME = 'guest'

export type CrawledSource = {
  sourceId: string
  /** 準備のクロールのジョブ ID(このデータソースの直近のクロール) */
  jobId: string
}

/** 組み込みの guest の、管理者が変えられる設定。 */
type GuestSettings = Pick<UpdateUserBody, 'enabled' | 'source_access'>

export type GuestUser = {
  update(changes: Partial<GuestSettings>): Promise<void>
}

type TestFixtures = {
  guest: GuestUser
}

type WorkerFixtures = {
  realBackend: RealBackendEnvironment
  adminApi: AdminApi
  crawledSource: CrawledSource
}

/**
 * crawledSource の準備(登録・クロール・反映待ち)の上限。実測は 5 秒前後。ジョブの終了待ち(60 秒)と
 * 反映待ち(10 秒)の上限を含められる値にする。
 */
const CRAWLED_SOURCE_SETUP_TIMEOUT_MS = 120_000

export const test = base.extend<TestFixtures, WorkerFixtures>({
  page: async ({ page }, use) => {
    const pageErrors: string[] = []
    page.on('pageerror', (error) => pageErrors.push(error.stack ?? error.message))

    await use(page)

    expect(pageErrors, 'ページで未捕捉の例外が起きました').toEqual([])
  },

  guest: async ({ adminApi }, use) => {
    const update = async (changes: Partial<GuestSettings>): Promise<void> => {
      const { role, enabled, source_access, version } = await adminApi.fetchUser(GUEST_USERNAME)
      await adminApi.updateUser(GUEST_USERNAME, {
        role,
        enabled,
        source_access,
        version,
        ...changes,
      })
    }
    const { enabled, source_access } = await adminApi.fetchUser(GUEST_USERNAME)

    await use({ update })

    await update({ enabled, source_access })
  },

  realBackend: [
    // eslint-disable-next-line no-empty-pattern -- Playwright の fixture は、依存がなくても分割代入で受け取る
    async ({}, use) => {
      await use(readRealBackendEnvironment())
    },
    { scope: 'worker' },
  ],

  adminApi: [
    async ({ playwright, realBackend }, use) => {
      const request = await playwright.request.newContext({
        baseURL: adminApiBaseUrl(realBackend.origin),
        storageState: ADMIN_STORAGE_STATE,
        // Cookie で書き込む要求は `Origin` が要る(ブラウザは自分で付ける)。
        extraHTTPHeaders: { Origin: realBackend.origin },
      })
      await use(createAdminApi(request))
      await request.dispose()
    },
    { scope: 'worker' },
  ],

  crawledSource: [
    async ({ realBackend, adminApi }, use) => {
      const sourceId = uniqueSourceId('crawled')
      const directory = createSourceDirectory(
        realBackend.documentsDir,
        sourceId,
        CRAWLED_SOURCE_DOCUMENTS,
      )
      // cron を設定する: S2 の「実行周期」のタイムゾーンの補足は、cron があるときだけ出る(タイムゾーンのテスト)。
      await adminApi.registerSource(
        fileSystemSourceBody(sourceId, directory.containerRoot, {
          schedule_cron: RARELY_FIRING_CRON,
        }),
      )
      const accepted = await adminApi.startCrawl(sourceId)
      const job = await adminApi.waitForJobToFinish(accepted.job_id)
      expect(job.status, `準備のクロール ${accepted.job_id} の状態`).toBe(
        CRAWLED_SOURCE_EXPECTED.jobStatus,
      )

      // ジョブの終端と、一覧・詳細・文書一覧で結果が読めることは別(OpenSearch の反映待ち)。
      // 画面を開く前に、テストが前提にする値がすべて API に出ていることを確かめる。
      await expect
        .poll(
          async () => {
            const [documents, detail, list] = await Promise.all([
              adminApi.listDocuments(sourceId, 'skipped'),
              adminApi.fetchSource(sourceId),
              adminApi.listSources(),
            ])
            const row = list.items.find((item) => item.source_id === sourceId)
            return {
              tabCounts: documents.tab_counts,
              documentCount: documents.document_count,
              detailLastCrawlJobId: detail.last_crawl?.job_id ?? null,
              listLastCrawlJobId: row?.last_crawl?.job_id ?? null,
            }
          },
          {
            message: `準備のクロールの結果が ${READ_LAG_TIMEOUT_MS} ミリ秒以内に API に反映されませんでした`,
            timeout: READ_LAG_TIMEOUT_MS,
            intervals: POLL_INTERVALS_MS,
          },
        )
        .toEqual({
          tabCounts: CRAWLED_SOURCE_EXPECTED.tabCounts,
          documentCount: CRAWLED_SOURCE_EXPECTED.documentCount,
          detailLastCrawlJobId: accepted.job_id,
          listLastCrawlJobId: accepted.job_id,
        })

      await use({ sourceId, jobId: accepted.job_id })
    },
    { scope: 'worker', timeout: CRAWLED_SOURCE_SETUP_TIMEOUT_MS },
  ],
})
