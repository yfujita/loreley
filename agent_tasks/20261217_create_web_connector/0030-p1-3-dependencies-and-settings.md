# 0030 P1-3(依存・設定・骨組み)の実装

日付: 2026-12-18
担当: code-implementer。メインが検証・コミット(2eb3781)

## 実施内容

- 依存(Crawler のみ): urllib3 2.8.0 → 2.8.1(`>=2.8.1,<3`)、lxml 6.2.1、protego 0.7.0 を追加。ほかのパッケージの版は変わらない。Docker イメージのビルドは成功(lxml はホイール。コンテナは起動せず、イメージは削除済み)
- `connectors/web/settings.py`(`WebSettings`。3.3 の全 18 項目と範囲)、`config.py` の `LORELEY_CRAWLER_WEB_*` の読み取り(違反は値を載せない `ConfigError`)、`registry.py` で `WebSettings` を再公開、依存ルールとそのテストの更新。**`web` のレジストリ登録はまだしない**(P1-8)

## 検証(メインが再実行)

`uv run pytest` 3711 passed・3 skipped(macOS の 3 件。変更前と同じ)、ruff・format・`uv lock --check` 問題なし。

## 既存テストの変更

`tests/architecture/test_dependency_rules.py`(許可表の完全一致・分類テスト)と `dependency_rules.py` を新しい規則に合わせた(設計書 12.2 の変更に対応する)。

## 設計が細かく決めていない点の仮決定(P1-11 で設計書に記録する)

1. `max_body_bytes` は環境変数を持たず、`config.py` が `documents.max_raw_bytes` を `config.web` に入れる(3.3・12.4 の読みが 2 通りあるため)。`WebSettings` の既定値 20 MiB は `DocumentsSettings` の既定値との一致をテストで固定
2. `user_agent` の既定値は `Loreley-Crawler/0.1`(`<版>` の決め方が未定。イメージは `--no-install-project` なのでパッケージの版を読めない)
3. `user_agent` の「ASCII」は印字可能 ASCII(0x20〜0x7E)と解釈(ヘッダ注入の防止)
4. `denied_networks` はカンマ区切り。`ip_network(strict=False)`(`10.0.0.5/24` は `10.0.0.0/24`。拒否が広がる側)
5. `ca_bundle_path` は `WebSettings` で絶対パス、`config.py` で読み取り可否を検査(PEM の中身は検査しない)。空文字列はエラー
6. 項目どうしの整合(バックオフの初期値 > 上限など)は検査しない(設計にない)

## 次

P1-4(URL)・P1-5(HTTP 通信)・P1-6a(文字コード・HTML)を並列に実施中(触るファイルを分けて指定)。
