// 2xx 応答の最小限の形の検査の表(SFE 5.3)。検査の関数は shared/api/responseShape.ts(SFE 12.1)。
//
// プロキシの誤配信・API の不具合・版のずれで、型と違う JSON が 2xx で届きうる。そのまま成功として Query に載せると、
// 画面の描画が実行時例外になり、エラー表示の仕組みに載らない。ここで**画面の描画に使う項目だけ**を検査し、
// 満たさなければ `invalid_response`(status つき)にする。全項目の厳密な検証ではない。
// nullable の項目(`|null`)も検査する。画面は null のときに欄を出さないので、欠落すると空の欄が出る。
//
// 表は手書きで、OpenAPI との整合は responseShapes.contract.test.ts が担保する(全 2xx 応答に項目があること、
// 項目が OpenAPI の required で、型と null 許容が一致すること)。
import type { ResponseShape } from '@/shared/api/responseShape'

const NUMBER = 'number'
const STRING = 'string'
const NULLABLE_STRING = 'string|null'
const NULLABLE_NUMBER = 'number|null'

/** キーは `メソッド 生成 SDK の url`(パスのテンプレート。パス値を含まない)。 */
export const RESPONSE_SHAPES: Readonly<Record<string, ResponseShape>> = {
  // ── SEP-01(検索)。件数行(`offset`・`limit` は「{a}–{b} 件目」。UI 5.5)・結果の行(UI 5.6)・ページング
  'GET /documents': {
    fields: { items: 'array', total: NUMBER, offset: NUMBER, limit: NUMBER },
    elements: {
      items: {
        document_id: STRING,
        source_id: STRING,
        title: STRING,
        index_status: STRING,
        digest: 'string[]',
        summary: NULLABLE_STRING,
        url: NULLABLE_STRING,
        path: NULLABLE_STRING,
        source_updated_at: NULLABLE_STRING,
        score: NULLABLE_NUMBER,
      },
    },
  },
  // ── SEP-02(本文のプレビュー)。見出し・出典・本文・続きの読み込み(UI 6.3)。`offset` は本文の区切りの key(SFE 5.8)
  'GET /documents/{document_id}': {
    fields: {
      title: STRING,
      source_id: STRING,
      url: NULLABLE_STRING,
      path: NULLABLE_STRING,
      content: NULLABLE_STRING,
      offset: NUMBER,
      next_offset: NULLABLE_NUMBER,
      total_length: NULLABLE_NUMBER,
      truncated: 'boolean',
    },
  },
  // ── SEP-03(データソースの一覧)。絞り込みの選択肢(UI 5.4)
  'GET /sources': {
    fields: { items: 'array' },
    elements: {
      items: {
        source_id: STRING,
        status: STRING,
        description: NULLABLE_STRING,
        document_count: NUMBER,
      },
    },
  },
}
