# 0004 調査: ビルド構成・型生成(R1)と Nginx のアクセスログ(R2)

## 実施した作業

- R1 を tech-advisor、R2 を web-researcher に依頼し、両方とも RESEARCH_COMPLETED を受け取った。
- メインエージェントが 0002 の完了条件を確認した(下記)。リポジトリのファイルは調査ファイル以外変更されていない(`git status` で確認)。

## R1 ビルド構成と型生成

- ファイル: `research/search-view-build-and-codegen.md`(現在の判断根拠)
- 結論(推奨):
  - ビルド構成は (c) 同じ `apps/web` 内で Search 専用の Vite 設定・別ビルド(例: `vite.search.config.ts`、出力先 `dist-search/`、共通部分は `mergeConfig`)。Admin 側のソース・`base: '/admin/'`・`dist/`・Nginx・HEALTHCHECK・EP-13・E2E を変えずに済み、Admin のコードが Search の初期ロードに乗らないことを構造で保証できる。
  - (a) 1 SPA は FMOD-P-17(遅延読み込みしない)・ESLint の動的 `import()` 禁止と衝突し、Admin の JS(約 829 kB)が Search に乗る。(b) マルチページは Vite 8.3.8 の dev/preview サーバーが未知パスを `/index.html` に書き換えるため `/admin/` の深いリンクが dev で壊れ、`base` の変更も波及する。
  - URL は `/search/`(`base: '/search/'`)。`/` の暫定 302 は Search View 実装時に行き先を `/search/` に替える。`/` に置く案は A 2.2 の「上記以外は Nginx の 404」が変わる。
  - 型生成は Hey API 0.99.0 の設定の配列(2 ジョブ)。`gen-api.sh` に Search の書き出し(実装済みの書き出し口)を 1 行、`gen-api-check.sh` に生成コードの `diff -r` を 1 行足す。`openapi/search-v1.json` と生成コードはコミットする。ci.yml・ci_changes.py は変えない。実施は Search View の実装タスク(または前提タスク)。
  - SD' 8 章の参考記述(`search-v1.json` 用の diff 追加)は不要(既存の検査が `openapi/` 全体を比べるため)。申し送りに注記する。
- 確度: 主要点は公式ソース・インストール済みの実物で確認済み。(b) の共通チャンク、(c) の dev サーバー 2 本と Vitest・vue-tsc・ESLint の組み合わせ、ビルド時間・イメージサイズの増分は未検証。Search の OpenAPI から `*InfiniteOptions` が生成されるかは未確認。
- 完了条件の確認: (a)〜(c) の比較表(出典つき)と推奨、型生成の実現方法(出典つき)、未確認点の明記がある → 満たす。

## R2 Nginx のアクセスログと検索語

- ファイル: `research/nginx-access-log-query.md`(現在の判断根拠)
- 結論:
  - HO-93 の「推測」は事実として確定できる。公式イメージ nginx:1.30.8-alpine の既定は `access_log /var/log/nginx/access.log main;`(stdout へのシンボリックリンク)で、`main` 形式の `$request` はクエリ文字列を含む。リポジトリの設定は既定を変えていない。
  - API 呼び出し `GET /api/search/v1/documents?q=...` は呼び出すたびに Nginx のログに残る。URL に反映しない場合も同じ。
  - URL に反映して増えるのは、HTML 取得時(直接入力・再読み込み・共有 URL)のログ行、Referer に入る `q`、ブラウザ側の記録(アドレスバー・履歴・共有 URL)。アプリ内遷移(`router.push`/`replace`)ではリクエストは送られない。
  - api(uvicorn)のログには `q` は残らない。
  - `pushState` は履歴を追加、`replaceState` は置換。どちらもアドレスバーの URL は変わる。Vue Router の `push`/`replace` に対応。
- 確度: 主要点は高い(一次情報)。Referer 経由の記録は仕様からの導出。`replaceState` の URL が閲覧履歴一覧に載るかは確度が低い。
- 完了条件の確認: HO-93 の推測を事実(出典つき)に確定できた → 満たす。
- ゲート 1 への示唆: サーバー側に `q` を残したくない場合の論点は URL 反映の有無ではなく、Nginx のログ設定・Referer・GET/POST。URL 反映で変わるのは主にブラウザ側の記録と Referer。

## 次にやること

- P1(機能設計書)の完了を待ち、R1・R2 のパスを渡して置き場の方針案を反映させる(必要なら)
- P1R → ゲート 1
- P3・P4 で R1 の 3.3〜3.6 と申し送り(前提タスクの HO、SD' 8 章の注記)を使う
