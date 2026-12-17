# フェーズ 1: `search/lib`(2026-12-13)

## 変更したファイル

`apps/web/src/search/lib/` に `searchParams.ts`・`keyword.ts`・`pagination.ts`・`errorView.ts`・`title.ts`・`externalLink.ts` と各 `*.test.ts` を追加した。既存ファイルの変更はない。

## 公開する形(後続フェーズが使う)

- `keyword.ts`: `MAX_KEYWORD_LENGTH`、`normalizeKeyword(raw) → { text, numCodePoints, isTooLong }`
- `searchParams.ts`: `MAX_SOURCE_IDS`、`readConditions(route.query) → { conditions, canonicalQuery, isCanonical, isSourceLimitExceeded }`、`toUrlQuery`、`toSearchApiQuery`、`viewOf → 'idle' | 'results'`、`isSearchTarget`
- `pagination.ts`: `PAGE_SIZE`・`MAX_RESULT_WINDOW`・`MAX_PAGE`、`pageOffset`、`lastPageOf`、`correctOutOfRangePage(page, total) → { page, isNoticeNeeded } | null`
- `errorView.ts`: `describeSearchError(error, 'search' | 'document' | 'sources') → { kind, isRetryable, note }`(文言は部品側)
- `title.ts`: `searchTitle`。`externalLink.ts`: `toLinkHref`

後続の注意:

- `isSourceLimitExceeded` は URL を `replace` した後の読み直しでは false になる。置き換えの前に保持する
- `refetch()` は `enabled` を見ないので `isSearchTarget` で判定してから呼ぶ
- `correctOutOfRangePage` に渡す `total` は、今の条件の最新の成功した取得のものだけ(SFE 5.6)
- 「{a}–{b} 件目」の計算は未作成(フェーズ 5 で `pagination.ts` に足す)

## 判断

- 空白の除去は両端から 1 文字ずつ進める(末尾の正規表現は長い空白で 2 乗の時間になる)
- `page` が配列なら最初の値を使う(Admin の一覧と同じ扱い。SFE は `q` にしか指定がない)

## SF-U-9 の (a)(b) の実行結果(SFE-U-15)

| 入力 | Node 25.2.1・jsdom・WebKit 27.2・Firefox 159 | Chromium 159 |
| --- | --- | --- |
| `https://` | 解析に失敗 | 同じ |
| `http://exa mple.com` | 解析に失敗 | **`http://exa%20mple.com/`(リンクになる)** |
| `https://[::1` | 解析に失敗 | 同じ |
| `https://例え.jp/` | `https://xn--r8jz45g.jp/` | 同じ |

- 差があるのは SF v0.2 9 章の表の 8 行目の 1 値だけ。表は「実装で固定」の行で、判定の規則(3.4.2)は変えていない。行き先は名前解決できないホストで、スキームとユーザー情報の検査は効く。そろえる(ホスト名の `%` を拒否する)のは設計の変更になるので行わない
- 単体テストは jsdom の結果(リンクにしない)で固定し、差をコメントに書いた。E2E の「リンクにならない例」にこの値は使わない
- フェーズ 9 で SF v0.2 9 章の 8 行目にこの実測を注記する(0005 の追記と一緒に `document-reviewer` の対象にする)

## 検証(メインエージェントが再実行)

`typecheck`・`lint`・`format:check` 成功。`npm test` 202 ファイル・3698 件成功(+6 ファイル・197 件)。E2E は実行していない(lib はまだアプリから使われていない)。

## 次にやること

フェーズ 2(api の補強・契約テスト・QueryClient・起動の組み立て)
