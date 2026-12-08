# 0013 調査 R3(フロントエンドの外部仕様)と設計書への反映

## 実施した作業

- web-researcher に R3 を依頼し、RESEARCH_COMPLETED を受け取った。
  - ファイル: `research/search-frontend-external-specs.md`(現在の判断根拠)
  - 確度: インストール済みの実物(ソース・型定義、行番号つき)と公式ドキュメントで確認。キャッシュ共有時の具体的な症状、Search の SDK・Options の名前(Admin の生成物からの類推)は推測を含む
- メインエージェントの確認: 0002 の目的(ゲート 3 の前に案を確かめる)に対し、5 論点すべてに一次情報の根拠があり、修正が要る点が特定されている → 満たす。
- system-designer に結果を反映させた(`docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md`。版は v0.1 のまま。案の区分は変えていない)。書き込みはこのファイルだけ(`git status` で確認)。

## 調査の結論と反映

| 論点 | 結論 | 反映 |
|---|---|---|
| Vite の `cacheDir` | 相対パスは `root` 基準で解決される。キャッシュを分ける必要は確認済み(事前バンドルのハッシュに `root` が入る) | SFE-P-1: `root`・`cacheDir` を `apps/web` 基準の絶対パスで指定 |
| Playwright の `testIgnore` | `'search/**'` は `**/` が前置され絶対パスに照合されるため、パスに `search` があると Admin の spec がすべて除外される | SFE-P-22: `'**/tests/e2e/search/**'` に修正 |
| `fs.allow`・`emptyOutDir`・SPA フォールバック・`configFile` | 案どおりで確定 | SFE-U-2・U-4 を解消、SFE-U-1 は実機確認(ST-3)を残す |
| Hey API の配列設定 | ジョブごとに独立、`baseUrl` は `servers[0].url`、`offset` を持つ操作に `*InfiniteOptions` が出る | 5.1〜5.3 を確認済みに。名前は ST-4 で確認(SFE-U-3) |
| TanStack Query | 観察者 0 で取り消し、無限の取得の再取得は全ページを先頭から取り直す、`isFetchNextPageError` あり | 5.7・5.8 に注記(`isFetchNextPageError` を `isError` より先に判定、手書きの Options でも `signal` を渡す) |
| Playwright の webServer 配列 | 絞り込みに関係なく全サーバーが起動する | 9.2・ST-7: Admin の E2E だけでも Search の dev サーバーが起動すること、`globalSetup.ts` を 2 サーバーを温める形に変えること |

- 新たな未確認点: Admin の dev サーバーの依存走査が `src/search/index.html`・`dist-search/index.html` を対象にしうる(SFE-U-1 に追加。ST-3 で確認、問題なら Admin の `optimizeDeps.entries` を限る)。

## ゲート 3 への影響

- 判断事項 1〜6 の推奨・選択肢は変わらない。SFE-P-1・SFE-P-22 の中身の細部が変わった。

## 残る未決(SFE-U)

- U-1(ST-3 の実機確認)、U-3(ST-4 で生成物の名前)、U-5(E2E の所要時間の実測)、U-6(Vuetify の 5 項目)、U-7(プレビューの描画性能)、U-8(再試行と 429)、U-9(ビルド時間)、U-10(Python の版での空白の集合)

## 次にやること

- ゲート 3 でユーザーの承認を得る
