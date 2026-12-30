// 準備と期待値の取得に使う Admin API の呼び出し。ブラウザと同じく web(Nginx)経由で、実際の api に届く。
// テストのゾーンでは fetch を使わない(eslint.config.js)ので、Playwright の APIRequestContext で呼ぶ。
// 期待値は画面から読まずにここで独立に取り、画面の表示と突き合わせる。
import { expect, type APIRequestContext, type APIResponse } from '@playwright/test'

import type {
  ClusterResponse,
  DashboardResponse,
  DocumentListResponse,
  DocumentTab,
  JobAccepted,
  JobDetailResponse,
  JobStatus,
  RegisterSourceBody,
  SourceDetailResponse,
  SourceListResponse,
  SourceSettings,
  UpdateUserBody,
  User,
} from '@/admin/api'

/** web が api に中継する Admin API のパス(末尾のスラッシュが要る。呼び出しは先頭にスラッシュのない相対パスで書く)。 */
const ADMIN_API_PATH = '/api/admin/v1/'

/**
 * ジョブの終了待ちの上限。実測(フェーズ 2)はクロール起動から終端まで 2.8〜4.1 秒、別ジョブの後ろに並んでも約 6 秒。
 * リトライや worker の作り直しで、前の試行のクロールが実行待ちに残っていても収まる余裕をみる。
 * 呼び出し側のテスト・fixture の timeout(90 秒・120 秒)より短くする。
 */
export const JOB_FINISH_TIMEOUT_MS = 60_000

/**
 * 書き込み(登録・クロールの終了)が読み取り(EP-01・02・11)に反映されるまでの待ちの上限。
 * API 結合テストの READ_LAG_TIMEOUT_SECONDS(tests/integration/api/support.py)と同じ値。実測は 0.1 秒未満。
 */
export const READ_LAG_TIMEOUT_MS = 10_000

/** ポーリングの間隔(Playwright の expect.poll の intervals)。 */
export const POLL_INTERVALS_MS = [250, 500, 1_000]

/** 定期起動がまず起きない cron(2 月 29 日 3:00)。API 結合テストの RARELY_FIRING_CRON と同じ。 */
export const RARELY_FIRING_CRON = '0 3 29 2 *'

const TERMINAL_JOB_STATUSES: readonly JobStatus[] = [
  'succeeded',
  'partially_succeeded',
  'failed',
  'cancelled',
]
const TERMINAL_JOB_STATUS_PATTERN = new RegExp(`^(${TERMINAL_JOB_STATUSES.join('|')})$`)

export type AdminApi = {
  /** EP-13(GET /dashboard) */
  fetchDashboard(): Promise<DashboardResponse>
  /** EP-01(GET /sources) */
  listSources(): Promise<SourceListResponse>
  /** EP-02(GET /sources/{source_id}) */
  fetchSource(sourceId: string): Promise<SourceDetailResponse>
  /** EP-02 の HTTP ステータスだけ(反映待ちで、まだない 404 を失敗にしないため) */
  fetchSourceStatus(sourceId: string): Promise<number>
  /** EP-03(POST /sources) */
  registerSource(body: RegisterSourceBody): Promise<SourceSettings>
  /** EP-06(POST /sources/{source_id}/crawl-jobs)。起動オプションはどちらも指定しない */
  startCrawl(sourceId: string): Promise<JobAccepted>
  /** EP-10(GET /jobs/{job_id}) */
  fetchJob(jobId: string): Promise<JobDetailResponse>
  /** EP-10 を、ジョブが終端(成功・一部成功・失敗・取消)になるまで繰り返す */
  waitForJobToFinish(jobId: string): Promise<JobDetailResponse>
  /** EP-11(GET /sources/{source_id}/documents)。`tab` は必須(ないと 400) */
  listDocuments(sourceId: string, tab: DocumentTab): Promise<DocumentListResponse>
  /** EP-12(GET /opensearch/cluster) */
  fetchCluster(): Promise<ClusterResponse>
  /** EP-18(GET /users/{username}) */
  fetchUser(username: string): Promise<User>
  /** EP-19(PUT /users/{username}) */
  updateUser(username: string, body: UpdateUserBody): Promise<User>
}

/** `request.newContext` に渡す baseURL。 */
export function adminApiBaseUrl(origin: string): string {
  return new URL(ADMIN_API_PATH, origin).href
}

/** file_system のデータソースの登録の本文。設定値は S3 の入力と同じ形(TTL は日)。 */
export function fileSystemSourceBody(
  sourceId: string,
  root: string,
  overrides: Partial<Omit<RegisterSourceBody, 'source_id' | 'connector_type'>> = {},
): RegisterSourceBody {
  return {
    source_id: sourceId,
    connector_type: 'file_system',
    description: null,
    connector_config: {
      root,
      include_patterns: [],
      exclude_patterns: [],
      follow_symlinks: false,
      include_hidden: false,
    },
    ttl_days: 30,
    ratio_threshold_percent: 20,
    min_delete_count: 10,
    schedule_cron: null,
    ...overrides,
  }
}

async function readJsonOrThrow<T>(response: APIResponse, label: string): Promise<T> {
  if (!response.ok()) {
    // 準備の失敗をテストの失敗と見分けられるよう、応答の本文まで出す。
    throw new Error(
      `Admin API ${label} が ${response.status()} を返しました: ${await response.text()}`,
    )
  }
  return (await response.json()) as T
}

export function createAdminApi(request: APIRequestContext): AdminApi {
  const sourcePath = (sourceId: string) => `sources/${encodeURIComponent(sourceId)}`
  const userPath = (username: string) => `users/${encodeURIComponent(username)}`

  async function fetchJob(jobId: string): Promise<JobDetailResponse> {
    return readJsonOrThrow(
      await request.get(`jobs/${encodeURIComponent(jobId)}`),
      `GET /jobs/${jobId}`,
    )
  }

  return {
    async fetchDashboard() {
      return readJsonOrThrow(await request.get('dashboard'), 'GET /dashboard')
    },
    async listSources() {
      return readJsonOrThrow(await request.get('sources'), 'GET /sources')
    },
    async fetchSource(sourceId) {
      return readJsonOrThrow(
        await request.get(sourcePath(sourceId)),
        `GET /${sourcePath(sourceId)}`,
      )
    },
    async fetchSourceStatus(sourceId) {
      return (await request.get(sourcePath(sourceId))).status()
    },
    async registerSource(body) {
      return readJsonOrThrow(await request.post('sources', { data: body }), 'POST /sources')
    },
    async startCrawl(sourceId) {
      return readJsonOrThrow(
        await request.post(`${sourcePath(sourceId)}/crawl-jobs`, {
          data: { force_delete: false, rewrite_mode: false },
        }),
        `POST /${sourcePath(sourceId)}/crawl-jobs`,
      )
    },
    fetchJob,
    async waitForJobToFinish(jobId) {
      await expect
        .poll(async () => String((await fetchJob(jobId)).status), {
          message: `ジョブ ${jobId} が ${JOB_FINISH_TIMEOUT_MS} ミリ秒以内に終わりませんでした`,
          timeout: JOB_FINISH_TIMEOUT_MS,
          intervals: POLL_INTERVALS_MS,
        })
        .toMatch(TERMINAL_JOB_STATUS_PATTERN)
      // 終端の状態は変わらないので、取り直した値を返す。
      return fetchJob(jobId)
    },
    async listDocuments(sourceId, tab) {
      return readJsonOrThrow(
        await request.get(`${sourcePath(sourceId)}/documents`, { params: { tab } }),
        `GET /${sourcePath(sourceId)}/documents?tab=${tab}`,
      )
    },
    async fetchCluster() {
      return readJsonOrThrow(await request.get('opensearch/cluster'), 'GET /opensearch/cluster')
    },
    async fetchUser(username) {
      return readJsonOrThrow(await request.get(userPath(username)), `GET /${userPath(username)}`)
    },
    async updateUser(username, body) {
      return readJsonOrThrow(
        await request.put(userPath(username), { data: body }),
        `PUT /${userPath(username)}`,
      )
    },
  }
}
