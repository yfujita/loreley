# 設計書の起草(D1)

担当: system-designer。新規作成(旧版は変更なし)。

- indexer-architecture-v0.14(追補。現行版が大きく、変更が抽出だけのため)、indexer-module-structure-v0.6(全文)
- connector-file-system-v0.7、connector-web-v0.9、system-design-v0.15、product-design-v0.29、ui-design/admin/sources-v0.8

主な判断(理由は各設計書): 上限は固定値(arch 4.5.7)、詰め直しは xlsx のみ、DTD/NUL を含む部品は拒否、走査量上限だけ truncated、`ENCRYPTED_PDF`→`ENCRYPTED_DOCUMENT` と `EXPANDED_SIZE_EXCEEDED` 追加(内部名)。ユーザー確認が必要な判断はなし。

残り: 上限値の実測(G2)、`connector-interface-v0.4` の MIME 一覧の追従要否(レビューで判断)、レビュー(D2)。
