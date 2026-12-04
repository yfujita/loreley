# 0004 P1 変更検知と集約のスクリプト

作成日: 2026-12-04

## 実施した作業の概要

code-implementer が、標準ライブラリだけの Python スクリプトと単体テストを実装した。メインエージェントが、テストの再実行と判定規則の確認を行った。

## 変更したファイル

新規(`.github/scripts/`):
- `ci_changes.py`: 変更検知。判定規則の正本(`RULES`)
- `ci_result.py`: 結果集約(`ci-result` ジョブが使う)
- `test_ci_changes.py`、`test_ci_result.py`: 単体テスト

変更:
- `.gitignore`: `.github/scripts/__pycache__/` を追加(メインエージェント。`unittest discover` の実行で未追跡ファイルが出るため)

## 検証

- `python3 -m unittest discover -s .github/scripts`: 81 件すべて成功(実装者が実行、メインエージェントも再実行して確認。ローカルは Python 3.13.4。3.12 は CI で確認する)
- 実装者が `ruff check`・`ruff format`(`apps/api` の設定を借用)で指摘なしを確認
- 実装者が変異確認: `--no-renames` を外すとリネームのテストが失敗する
- `RULES` を 0002 の 2 章の表と突き合わせて一致を確認した(メインエージェント)

## インターフェース(P2 以降が使う)

`ci_changes.py`:
- 呼び出し: `python3 .github/scripts/ci_changes.py`(引数なし。`changes` ジョブは `fetch-depth: 0` で checkout する)
- 入力: `GITHUB_EVENT_NAME`、`GITHUB_EVENT_PATH`(GitHub が自動設定)
- 出力(`$GITHUB_OUTPUT`。すべて文字列): `python_components`・`it_components`(JSON 配列。`indexer`・`crawler`・`api` の部分集合)、`web`・`openapi`・`e2e`・`ci_scripts`(`true`/`false`)、`all`、`reason`
- 終了コードは常に 0。判定に失敗したら全件に倒す

`ci_result.py`:
- 呼び出し: `python3 .github/scripts/ci_result.py`。`env: NEEDS_JSON: ${{ toJSON(needs) }}` で渡す(`run:` に式を直接埋め込まない)
- `changes` の出力は `needs.changes.outputs` から読む
- `needs` は `changes, ci-scripts, python, web, openapi, e2e, e2e-report, it` の 8 つを必ず全部入れる
- flaky の件数は `needs.e2e-report.outputs.flaky_count` から読む。**P3 の `e2e-report` は、この名前の出力を書く**
- 終了コード: 成功 0、失敗 1

## 判断・設計上の理由

- 「変更 0 件」(git が成功して差分が空)は、意味のある空として扱い、テストを実行しない。原因不明の失敗(git の失敗、`before` が全 0、SHA の不正、イベントの欠落)は全件に倒す。空コミットのたびに全件を実行しないため。変えるなら `decide_from_paths` の空の分岐 1 か所。
- マッチは `fullmatch` の正規表現(プレフィックスの誤爆を防ぐ)。直下の `*.md` は `[^/]+\.md`。
- SHA は 40 桁または 64 桁の 16 進数だけを許可する(`-` 始まりの値を git に渡さないため)。

## 未対応事項

- ローカルの Python は 3.13.4。3.12 での実行は CI(`ci-scripts` ジョブ)で確認する。
- README の依存関係の表は、P6 で `ci_changes.py` の `RULES` と同期させる。

## 次にやること

- P2(ワークフローの骨格と単体系のジョブ)を code-implementer に依頼する。
