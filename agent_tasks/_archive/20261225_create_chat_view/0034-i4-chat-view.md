# I4 Chat View の実装

## 実施内容(code-implementer)

- `apps/web/src/chat/` と `vite.chat.config.ts`、`/chat/` の配信と CSP、Search View の Chat への導線(有効なときだけ)
- `externalLink`・`SourceTag`・`MascotImage`・`StateIllustration`・ロゴ(`AppLogo`)・画像を `shared/` へ移動
- E2E(`chat-chromium`、ポート 15175)、実バックエンドのスモーク(`mcp`・`chat`・`llm-stub` を追加。Chat 2 件)
- `.claude/rules/e2e-testing.md`・`CLAUDE.md`(Web UI の行)・README

## 判断

- ダブルクリックの 2 回目を無視する扱いを、設計の「中止」に加えて「送信」にも掛けた(戻った質問の再送を防ぐ)

## 検証

- 実装者: 単体 4437 件、E2E 863 件中 861 件成功(失敗 2 件は、spec の判定の修正後の再実行と単独再実行で成功。`sourceWeb.spec.ts:143` の時間切れの原因は未確認)、スモーク 12 件、Chat の結合 18 件、API の結合 188 件(19 skip)、CHAT-V-6・V-7 の再確認
- メインで再実行: `gen:api:check`・`lint`・`format:check`・`build`・`test`、`.github/scripts` 169 件、Chat と `chatLink` の E2E 20 件。すべて成功

## 未確認

- スクリーンリーダー、実際の日本語入力の変換確定、Safari・Firefox・iOS、bfcache、実 LLM

## 次にやること

- レビュー(code / test / web-ui / document)。UI レビュー用に compose `loreley-it` を起動中(LLM はスタブ。終了後に `down -v`)
