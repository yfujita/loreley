# Search View フロントエンド設計書 v0.3(差分版: Chat View への導線と、共有する部品の移動)

- 版: v0.3(**差分版**。v0.2 に対する変更だけを書く。記載のない事項・節・ID は `ui-search-frontend-v0.2.md`、そこにもなければ `ui-search-frontend-v0.1.md` のまま。読む順は v0.1 → v0.2 → v0.3)
- 更新日: 2026-12-25
- 前版: `ui-search-frontend-v0.2.md`(変更しない)
- 状態: 設計済み・未実装(タスク `20261225_create_chat_view`)。設計判断はすべてユーザーが承認した(「Chat の G1-n・G2」は `../../api/chat/chat-api-v0.1.md` 0 章の凡例による)
- 改訂の要点: (1) Chat View への導線を足す。(2) Chat View も使う部品を `search/` から `shared/` に移す。見た目と動作は変えない
- 変更した節: 1.1・3.8・4.3・11・12.5(新設)・20.3
- 設計の本文は `../../ui-chat/ui-chat-frontend-v0.1.md`(以下 CFE)が正本。本書は、Search View の既存の判断がどう変わるかだけを書く

## 1.1 範囲(変更)

- 「Search API だけを呼び」を、「Search API と、Chat が有効かを返す CEP-02(`GET /api/chat/v1/status`)だけを呼び」に変える。Admin API を呼ばないことは変えない。
- CEP-02 の読み取りは `shared/api/chatStatus.ts` にあり(CFE 4.3)、`search/queries/chatStatus.ts` が使う。`search/api/` は Search API 専用のまま。

## 3.8 画像の置き場(SFE-P-31 の変更)

- キャラクターの画像を `src/search/assets/mascot/` から `src/shared/assets/mascot/` に移す。静的 `import` でハッシュ付きの資産にすることと、`publicDir` を使わないことは変えない。Search と Chat のビルドは、それぞれの出力に画像を持つ。

## 4.3 シェル(変更)

- 「ナビを置かない」の例外として、`SearchShell` に導線のスロットを 1 つ足す。`form` と検索欄の要素を作り直さないことは変えない。導線が後から現れても、ほかの要素の位置とフォーカスを動かさない。
- 位置・Tab の順は `docs/v0.x/ui-design/search-view-v0.3.md`。

## 11. ディレクトリ構成(SFE-P-30 の変更)

| 部品 | 変更 |
| --- | --- |
| `lib/externalLink.ts` | `shared/lib/externalLink.ts` へ移す |
| `SourceTag`・`MascotImage`・`StateIllustration` | `shared/ui/` へ移す |
| `SearchLogo` | `shared/ui/AppLogo.vue` に移し、副題と大きさを引数にする。`shared/` は Search の型(`SearchView`)を import できないため |
| `ChatLink`(新設) | `search/components/`。`/chat/` への `<a>` |
| `queries/chatStatus.ts`(新設) | CEP-02 を 1 回だけ読む。再試行しない |

## 12.5 `shared/` へ移した後の確認(新設)

- 部品のテストも一緒に移す。Search の E2E と見た目が変わらないことを確かめる。
- 既存の単体テストと E2E では、CEP-02 の既定のモックを「無効」にする(CFE 8.1)。

## 20.3 判断(追加)

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| SFE-P-30・31(変更) | 確定(VR-11)した置き場のうち、上の 3.8・11 章の部品と画像を `shared/` に移す | 確定(Chat の G2) | 3.8・11 |
| SFE-P-37(追加) | 導線はスロットと `ChatLink` で足し、CEP-02 は `queries` で読む | 確定(Chat の G2)。有効なときだけ出すことは確定(Chat の G1-11) | 4.3・11 |
