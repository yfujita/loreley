// 2xx 応答の最小限の形の検査の表(SFE 5.3)。検査の関数は shared/api/responseShape.ts(SFE 12.1)。
//
// プロキシの誤配信・API の不具合・版のずれで、型と違う JSON が 2xx で届きうる。そのまま成功として Query に載せると、
// 画面の描画が実行時例外になり、エラー表示の仕組みに載らない。ここで**画面の描画に使う項目だけ**を検査し、
// 満たさなければ `invalid_response`(status つき)にする。全項目の厳密な検証ではない。
import type { ResponseShape } from '@/shared/api/responseShape'

/** キーは `メソッド 生成 SDK の url`(パスのテンプレート。パス値を含まない)。 */
export const RESPONSE_SHAPES: Readonly<Record<string, ResponseShape>> = {
  // ── SEP-01(検索)。件数行・結果の行・ページング
  'GET /documents': {
    fields: { items: 'array', total: 'number' },
    elements: { items: { document_id: 'string', title: 'string', digest: 'array' } },
  },
  // ── SEP-02(本文のプレビュー)。本文と続きの読み込み
  'GET /documents/{document_id}': {
    fields: { content: 'string|null', next_offset: 'number|null', total_length: 'number|null' },
  },
  // ── SEP-03(データソースの一覧)。絞り込みの選択肢
  'GET /sources': {
    fields: { items: 'array' },
    elements: { items: { source_id: 'string' } },
  },
}
