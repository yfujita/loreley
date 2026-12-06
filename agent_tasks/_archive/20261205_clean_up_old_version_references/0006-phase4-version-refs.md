# 0006 フェーズ 4: コード・README の旧版参照の追従(PR-2)

作成: 2026-12-06 / 工程: フェーズ 4(0002)。前の記録: 0005。PR-1(#86)マージ後。ブランチ `docs/issue-48-update-version-refs`。**開始時の main の SHA(レビューの比較基準): `81c4a62708131a4bf4e777c5ee585a15996fd492`**。

## 1. 実施

0003 の 2 章「直す行」を、文書名ごとの置換表(スクラッチパッドのスクリプト。対象ファイルと行を限定し、行ごとに文書名-版の文字列だけを置換)で修正した。sed の一括置換は使っていない。置換表: admin-api-architecture(v0.1・v0.3→v0.6)、admin-api(v0.1・v0.3・v0.4→v0.6)、api-base-design(v0.1→v0.6)、crawler-api・crawler-architecture(v0.4→v0.6)、crawler-module-structure(v0.5→v0.7)、crawler-design-decisions(v0.4→v0.5)、indexer-architecture(v0.10→v0.11)、loreley-deletions・search-index(v0.9→v0.10)、ui-admin-frontend-module-structure(v0.2→v0.7)、ui-admin-frontend-architecture(v0.2→v0.6)。

結果: **31 ファイル・62 行(+62/−62)**。0003 の見込み(62 行・31 ファイル)と一致。

## 2. 検証

- 機械検査: `git diff -U0` の `-`/`+` の組 62 組すべてで、`v0\.N` を同じ記号にすると一致(版の文字列以外の差分なし。不一致 0)。新しい版の使われ方は、各文書の最新版のみ(connector-file-system v0.3・indexer-api v0.10 は既に最新で変更なし)
- 旧版の文字列の grep(`apps`・`tests`・`deploy`・`infra`・`scripts`・`.github`・ルート README): 残る旧版はすべて 0003 の 3 章の「直さない」(`apps/api/README.md:5`、`apps/indexer/README.md`、`apps/web/README.md:5`、`tests/integration/api/README.md:139`、`tests/integration/indexer/test_01_startup.py`、`document_id_vectors.json` は最新の v0.10)
- `apps/web`: `npm run lint` 通過、`npm run format:check` 通過、`vitest run tests/support/dependencyRules.test.ts tests/support/dependencyMatrix.test.ts` 226 passed
- `apps/indexer`: `ruff check` 通過、`ruff format --check` 191 files formatted、`pytest` 2119 passed(40.99s)
- `tests/integration/{api,crawler,indexer}`: `ruff check` 通過。`pytest --collect-only` の件数は api 41・crawler 17・indexer 40(変更前と同じ)。`ruff format --check` は api・crawler が通過、**indexer は `tests/integration/indexer/samples/README.md:44` の 1 ファイルが「reformatted」と出るが、変更前(stash)でも同じで、本タスクの変更とは無関係**(CI はこのディレクトリの format を検査しない。範囲外の持ち越し)
- IT・E2E はローカルで実行しない(0002 の 5 章の理由: コメント・docstring・README だけで挙動が変わらない。ポート 9200・8000・8001 固定。CI の `ci-result` で確認する)

## 3. 直さなかったもの(0003 の 3 章のとおり。理由は 0003)

`apps/indexer/README.md` L3・L159(本文 L227・L245・L309 が v0.9 の前提。**ユーザーへ報告**)、`apps/api/README.md:5`(Z-2)、`apps/web/README.md:5` と Web のコメント 12 か所(Z-1)、`apps/crawler/README.md:5・7`、`tests/integration/api/README.md:139`、`document_id_vectors.json`、`.claude/agents/web-ui-designer.md:53`、`tests/integration/indexer/test_01_startup.py`(9.8 が元から合わない)。

範囲外の元からのずれ(0003 の 3 章): `tests/integration/crawler/test_30_ttl_deletion.py:12` の「9.8(割合ルール)」、`tests/integration/api/test_30_queries.py:16` の AAA-U-1、`tests/integration/indexer/README.md` の IT-01 行の「arch 9.8」、`apps/indexer/README.md` L227・L245・L309。ほかに `tests/integration/indexer/samples/README.md` の format。

## 4. 次

code-reviewer(5-2。比較基準 `81c4a62`)→ PR-2 → `ci-result`(E2E・IT が動く。30〜45 分)→ task-reviewer。
