# フェーズ 0: 準備と基準値(2026-12-13)

## 実施した作業

- ユーザーがプラン(0002)を承認した(2026-12-13。「プランを承認する」)。
- ブランチ `feature/search-view-ui` を作った。**基準の SHA は `0174c2e19a27d16d40c58fb8c115dfb99f3c7dab`**(`origin/main` と一致)。
- `0001`・`0002`・`STATUS.md` をコミットした(`8067fb4`)。

## 基準値(`apps/web`。Node v25.2.1、既存の `node_modules`)

| 項目 | 値 |
| --- | --- |
| Vitest | 196 ファイル・3501 件が成功(168 秒) |
| E2E の件数(`--list`) | `search/` 2 件、`admin/` 715 件、`infrastructure/` 14 件 |
| `npm run build` | 成功(実時間 52 秒)。Search の JS は 189.40 kB(gzip 72.20 kB) |

ポート 5174・15173・15174・9200・8000・8001 は、実行時点で空き。

## SFE-U-10(HO-101 の (6))の実測

`uv run --project apps/api python`(Python 3.12.11、Unicode 15.0.0)で全コードポイントの `str.isspace()` を判定した。**29 文字で、SFE v0.1 5.9 の集合と一致した**(どちらか一方だけの文字はない)。`keyword.ts` は設計の集合のとおりに作る。

## 次にやること

- フェーズ 0B(Vuetify の先行確認)、フェーズ 1(`search/lib`)
