// 閲覧範囲のテストで、共有のデータソース(crawledSource)の外に作る 2 つ目のデータソース。
import type { APIRequestContext } from '@playwright/test'

import type { DocumentSearchResponse } from '@/search/api'

import {
  fileSystemSourceBody,
  POLL_INTERVALS_MS,
  READ_LAG_TIMEOUT_MS,
  type AdminApi,
} from './adminApi'
import { createSourceDirectory } from './documentsDir'
import { expect } from './realBackendTest'
import { CRAWL_TEST_DOCUMENTS } from './seedDocuments'

/** 共有のデータソース(crawledSource)と、ここで作るデータソースの両方の本文にある語。 */
export const KEYWORD = '実バックエンドのスモークテスト用の文書'
export const SEARCH_PATH = '/api/search/v1/documents'

/** 登録してクロールし、`request`(管理者のブラウザ)の検索で全部の文書が見えるまで待つ。 */
export async function createSearchableSource(
  adminApi: AdminApi,
  documentsDir: string,
  sourceId: string,
  request: APIRequestContext,
): Promise<void> {
  const directory = createSourceDirectory(documentsDir, sourceId, CRAWL_TEST_DOCUMENTS)
  await adminApi.registerSource(fileSystemSourceBody(sourceId, directory.containerRoot))
  const accepted = await adminApi.startCrawl(sourceId)
  const job = await adminApi.waitForJobToFinish(accepted.job_id)
  expect(job.status).toBe('succeeded')

  await expect
    .poll(
      async () => {
        const response = await request.get(SEARCH_PATH, {
          params: { q: KEYWORD, source_ids: sourceId },
        })
        return ((await response.json()) as DocumentSearchResponse).total
      },
      { timeout: READ_LAG_TIMEOUT_MS, intervals: POLL_INTERVALS_MS },
    )
    .toBe(CRAWL_TEST_DOCUMENTS.length)
}
