// SEP-01 `GET /documents` のフィクスチャ。生成した型(スキーマ名の型)で `satisfies` する。
import type { DocumentSearchItem, DocumentSearchResponse } from '@/search/api'

/** 原文の URL が https の行(タイトルがリンクになる)。要約・関連箇所・スコアがある。 */
const linkableRow = () =>
  ({
    document_id: 'doc-expense',
    source_id: 'demo-handbook',
    title: '経費精算の手順',
    index_status: 'indexed',
    digest: [
      '経費の精算は、発生した月の翌月 5 営業日までに申請します。',
      '領収書は原本を保管してください。',
    ],
    summary: '経費精算の申請期限と、必要な書類をまとめた手順書です。',
    url: 'https://wiki.example.com/pages/1001',
    path: null,
    source_updated_at: '2026-11-20T01:02:00.000Z',
    score: 7.428,
  }) satisfies DocumentSearchItem

/** URL が `javascript:` の行(タイトルはリンクにならない)。要約はない。 */
const unsafeUrlRow = () =>
  ({
    document_id: 'doc-unsafe-url',
    source_id: 'demo-handbook',
    title: '出張旅費の規程',
    index_status: 'indexed',
    digest: ['出張の旅費は、経路と金額を申請書に書きます。'],
    summary: null,
    url: 'javascript:alert(1)',
    path: null,
    source_updated_at: '2026-10-02T03:15:00.000Z',
    score: 3.1,
  }) satisfies DocumentSearchItem

/** URL がない行(ファイルシステムのデータソース。タイトルはリンクにならない)。更新日もない。 */
const pathOnlyRow = () =>
  ({
    document_id: 'doc-path-only',
    source_id: 'demo-archive',
    title: '旧経費システムの操作',
    index_status: 'indexed',
    digest: ['旧システムでの経費の入力は、次の画面から行います。'],
    summary: null,
    url: null,
    path: '/archive/expense/manual.md',
    source_updated_at: null,
    score: 1.02,
  }) satisfies DocumentSearchItem

/** 本文を抽出できなかった行(関連箇所・要約・プレビューの操作がない)。 */
const extractFailedRow = () =>
  ({
    document_id: 'doc-extract-failed',
    source_id: 'demo-archive',
    title: '経費の一覧表',
    index_status: 'extract_failed',
    digest: [],
    summary: null,
    url: null,
    path: '/archive/expense/list.xlsx',
    source_updated_at: '2025-04-01T00:00:00.000Z',
    score: 0.64,
  }) satisfies DocumentSearchItem

/** ページの移動を確かめるための行。`number` は全体で何件目か(1 始まり)。 */
const numberedRow = (number: number) =>
  ({
    document_id: `doc-${number}`,
    source_id: 'demo-handbook',
    title: `手順書 ${number}`,
    index_status: 'indexed',
    digest: [`手順書 ${number} の関連箇所です。`],
    summary: null,
    url: null,
    path: `/handbook/procedure-${number}.md`,
    source_updated_at: '2026-09-01T00:00:00.000Z',
    score: 1,
  }) satisfies DocumentSearchItem

export const searchResults = {
  /** 1 ページに収まる 4 件。リンクになる行は先頭の 1 件だけ */
  mixed: () =>
    ({
      items: [linkableRow(), unsafeUrlRow(), pathOnlyRow(), extractFailedRow()],
      total: 4,
      offset: 0,
      limit: 10,
    }) satisfies DocumentSearchResponse,
  noMatches: () => ({ items: [], total: 0, offset: 0, limit: 10 }) satisfies DocumentSearchResponse,
  /** `total` 件のうち、`offset` から始まる 1 ページ分。範囲外の `offset` では行がない */
  page: (offset: number, total: number) =>
    ({
      items: Array.from({ length: Math.max(0, Math.min(10, total - offset)) }, (_, index) =>
        numberedRow(offset + index + 1),
      ),
      total,
      offset,
      limit: 10,
    }) satisfies DocumentSearchResponse,
}
