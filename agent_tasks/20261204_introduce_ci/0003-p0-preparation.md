# 0003 P0 準備

作成日: 2026-12-04

## 実施した作業の概要

ユーザーが 0002 のプラン(改訂後)を承認した(2026-12-04。前提事項 A・B・C を含む)。P0 として、基準コミットの記録、機能ブランチの作成、ツールの版と actionlint の実行手段の確認を行った。

## 結果

- 基準コミット(レビューの比較基準): `ca30f2c9fdf9048d1f868708b73eed7ee56cfa5b`(main の HEAD)
- 機能ブランチ: `feature/56-introduce-ci`(ローカルのみ。push していない)
- 作業ツリー: `agent_tasks/20261204_introduce_ci/` が未追跡(コミット対象)。ほかに変更なし
- ローカルの版:
  - uv 0.13.8(ローカル)。Docker イメージのビルドは `UV_VERSION=0.13.7`(`apps/{api,crawler,indexer}/Dockerfile`)。**CI の setup-uv は 0.13.7 に固定する**(C6。イメージと揃える)
  - Node: ローカルは v25.2.1 だが、`apps/web/.nvmrc` は `24.15.0`。**CI は `.nvmrc` に合わせる**(`node-version-file: apps/web/.nvmrc`)
  - Python: 3.12(各 `pyproject.toml` は `>=3.12,<3.13`)
- actionlint: ローカルに未導入。Docker(20.10.13)は起動している。`docker run rhysd/actionlint:<版>` で実行する(P2 で版を選び、イメージの取得時にユーザーへ確認は不要と判断。ただしホストへのインストールはしない)
- gh: 2.103.3、`yfujita` でログイン済み。リポジトリは PUBLIC
- `.github/` は未作成

## 判断・設計上の理由

- uv は Dockerfile と同じ 0.13.7 に固定し、IT のイメージビルドと単体テストで版を揃える。
- Node はローカルの版ではなく `.nvmrc` を正とする。

## 未対応事項

- なし(P0 完了)

## 次にやること

- P1(変更検知と集約のスクリプト)を code-implementer に依頼する。
