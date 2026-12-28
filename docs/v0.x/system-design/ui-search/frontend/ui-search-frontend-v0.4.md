# Search View フロントエンド設計書 v0.4(差分版: 絞り込みの部品の移動)

- 版: v0.4(**差分版**。v0.3 に対する変更だけを書く。記載のない事項・節・ID は `ui-search-frontend-v0.3.md`、そこにもなければ v0.2、v0.1 のまま。読む順は v0.1 → v0.2 → v0.3 → v0.4)
- 更新日: 2026-12-28
- 前版: `ui-search-frontend-v0.3.md`(変更しない)
- 状態: 実装済み(タスク `20261228_chat_source_filter`。GitHub Issue #168)。区分「採用(#168-Dn)」は `../../api/chat/chat-api-v0.2.md` 0 章の凡例による
- 改訂の要点: Chat View も使うデータソースの絞り込みの部品を、`search/` から `shared/` に移す。**Search View の見た目・動作・URL・API の呼び出しは変えない**
- 変更した節: 11・12.5・20.3
- 移した部品の設計は `../../ui-chat/ui-chat-frontend-v0.2.md`(以下 CFE v0.2)2 章が正本

## 11. ディレクトリ構成(SFE-P-30 の変更)

| 部品 | 変更 |
| --- | --- |
| `SourceFilter`・`SourceMenu` | `shared/ui/` へ移す。Chat と違う文言・表示は props で受け、既定値を Search View の今の表示にする |
| `MAX_SOURCE_IDS`(`lib/searchParams.ts`) | `shared/lib/sourceFilter.ts` へ移す。`searchParams.ts` と `SearchResults` は、そこから import する |
| 型 `SourceListState` と `hasNoSources`(`lib/sourceListState.ts`) | 同上。`toSourceListState` は `search/lib` に残す |

- 一覧の取得(`queries/sources.ts`)、URL との対応(`useSearchConditions`)、`SearchPage` のつなぎは変えない。
- `SourceMenu` に足す `commit()` は、Search View では呼ばない。メニューを開いたまま「検索」を押したときの動きは、今のままとする。

## 12.5 `shared/` へ移した後の確認(追加)

- 部品のテストも一緒に移す。Search の E2E(`tests/e2e/search/`)は変えずに通ることを確かめる。`data-testid` も変えない。

## 20.3 判断(追加)

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| SFE-P-30(変更) | 絞り込みの部品と、その型・定数を `shared/` に移す | 採用(#168-D12) | 11 |
