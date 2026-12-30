// 2xx 応答の最小限の形の検査の表(E 5.3・F 3.3)。検査の関数は shared/api/responseShape.ts(SFE 12.1)。
//
// 生成型は応答を型どおりと信じるが、プロキシの誤配信・API の不具合・版のずれで、型と違う JSON が 2xx で届きうる
// (例: Dashboard が `{"status":"ok"}`)。そのまま成功として Query に載せると、画面の view model が実行時例外になり、
// エラー表示の仕組みに載らない。ここで、**画面の描画と管理操作の成功判定に使う項目だけ**を検査し、満たさなければ
// `invalid_response`(status つき)にする。全項目の厳密な検証(スキーマの完全な検証)ではない。
//
// 表は手書きで、OpenAPI との整合は responseShapes.contract.test.ts が担保する(全 2xx 応答に項目があること、
// 項目が OpenAPI の required で、型と null 許容が一致すること)。
//
// 検査する項目は、nullable でない(null を許さない)ものと、画面が null と undefined を区別して使うもの(`|null`)に限る。
// 値は検査しても、診断・エラーメッセージには含めない。
import type { ResponseShape } from '@/shared/api/responseShape'

const NUMBER = 'number'
const STRING = 'string'

// ユーザー管理(U1・U3)の `User`。一覧の行と、編集画面の初期値・保存の条件(`version`)に使う項目
const USER_FIELDS = {
  username: STRING,
  role: STRING,
  enabled: 'boolean',
  password_change_required: 'boolean',
  is_guest: 'boolean',
  needs_public_approval: 'boolean',
  source_access: 'object',
  updated_at: STRING,
  version: STRING,
} as const
const USER_SHAPE: ResponseShape = {
  fields: USER_FIELDS,
  nested: { source_access: { mode: STRING, source_ids: 'string[]' } },
}

/** キーは `メソッド 生成 SDK の url`(パスのテンプレート。`/jobs/{job_id}` など。パス値を含まない)。 */
export const RESPONSE_SHAPES: Readonly<Record<string, ResponseShape>> = {
  // ── EP-01・02(S1・S2)
  'GET /sources': {
    fields: { items: 'array', unavailable: 'object' },
    elements: { items: { source_id: STRING, unavailable: 'object' } },
  },
  'GET /sources/{source_id}': {
    // `description` は S2・S4 が `null` と文字列を分けて読む(キーの欠落・型違いで `.trim()` が例外になる)
    fields: {
      source_id: STRING,
      index: 'object',
      unavailable: 'object',
      description: 'string|null',
    },
  },
  // ── EP-03・04(S3・S4 の保存。成功したら `source_id` の S2 へ遷移する)
  'POST /sources': { fields: { source_id: STRING, status: STRING } },
  'PUT /sources/{source_id}': { fields: { source_id: STRING, status: STRING } },
  // ── EP-05・06(受付。スナックバーと J2 への遷移に `job_id` を使う)
  'POST /sources/{source_id}/crawl-jobs': { fields: { job_id: STRING, source_id: STRING } },
  'POST /sources/{source_id}/delete-jobs': { fields: { job_id: STRING, source_id: STRING } },
  // ── EP-07(取消。文言は `status` で分岐する)
  'POST /jobs/{job_id}/cancel': { fields: { job_id: STRING, status: STRING } },
  // ── EP-08(ロック解放。`released=false` は成功の文言にしない)
  'DELETE /sources/{source_id}/lock': { fields: { source_id: STRING, released: 'boolean' } },
  // ── EP-09・10(J1・J2)
  'GET /jobs': {
    fields: {
      items: 'array',
      total: NUMBER,
      page: NUMBER,
      items_per_page: NUMBER,
      window_limit: NUMBER,
      unavailable: 'object',
    },
    elements: {
      items: { job_id: STRING, source_id: STRING, cancellable: 'boolean', unavailable: 'object' },
    },
  },
  'GET /jobs/{job_id}': {
    fields: {
      job_id: STRING,
      source_id: STRING,
      cancellable: 'boolean',
      cancel_after_finish_notice: 'boolean',
      warnings: 'array',
      unavailable: 'object',
    },
    // `warnings[]` の要素は、オブジェクトであること(中身の `code` は features が型ガードで読む)
    elements: { warnings: {} },
  },
  // ── EP-11(X1)。行は判別子のない 4 型で、どの型の行も `unavailable` を持つ
  'GET /sources/{source_id}/documents': {
    fields: {
      items: 'array',
      tab: STRING,
      total: NUMBER,
      page: NUMBER,
      items_per_page: NUMBER,
      window_limit: NUMBER,
      tab_counts: 'object',
      unavailable: 'object',
    },
    elements: { items: { unavailable: 'object' } },
  },
  // ── EP-12(O1)。マトリクス・概況・警告が反復・参照する項目
  'GET /opensearch/cluster': {
    fields: {
      cluster: 'object',
      indices: 'array',
      nodes: 'array',
      shards: 'array',
      truncated: 'boolean',
      total_indices: NUMBER,
      fetched_at: STRING,
    },
    nested: {
      cluster: {
        name: STRING,
        status: STRING,
        node_count: NUMBER,
        active_shards: NUMBER,
        relocating_shards: NUMBER,
        initializing_shards: NUMBER,
        unassigned_shards: NUMBER,
      },
    },
    elements: {
      nodes: { name: STRING },
      indices: { name: STRING, status: 'string|null', document_count: 'number|null' },
      // `node` は未割り当てのとき null。キーがないものを「未割り当て」と取り違えないよう、キーの存在を検査する
      shards: { index: STRING, shard: NUMBER, role: STRING, state: STRING, node: 'string|null' },
    },
  },
  // ── EP-15(O1 のリクエスト送信)。画面は `status`・`body`・`truncated` で結果を描く(`content_type` は使わない)。
  // OpenSearch の 4xx・5xx も 200 の `status` に載るので、`status` の値は検査しない(数値であることだけ)
  'POST /opensearch/request': {
    fields: { status: NUMBER, content_type: 'string|null', body: STRING, truncated: 'boolean' },
  },
  // ── EP-13(D1)。タイルが参照する項目
  'GET /dashboard': {
    fields: { components: 'array', checked_at: STRING },
    elements: {
      components: { id: STRING, state: STRING, checked_at: STRING, reason: 'string|null' },
    },
  },
  // ── EP-14(シェル)。項目はすべて nullable で、画面は欠落を null と同じに扱う
  'GET /meta': { fields: {} },
  // ── EP-16〜20(U1〜U3)
  'GET /users': { fields: { items: 'array' }, elements: { items: USER_FIELDS } },
  'POST /users': USER_SHAPE,
  'GET /users/{username}': USER_SHAPE,
  'PUT /users/{username}': USER_SHAPE,
  'PUT /users/{username}/password': USER_SHAPE,
}
