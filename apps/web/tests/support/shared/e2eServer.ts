// E2E の dev サーバーの場所。`playwright.config.ts` と各 spec が共有する(ポートの重複定義を避ける)。
// 専用ポート: 手動確認・UI レビュー用の dev サーバー(5173・5174)と衝突させず、既存のサーバーも再利用しない。
export const E2E_PORT = 15173
export const E2E_HOST = `localhost:${E2E_PORT}`
/** 末尾のスラッシュが要る(相対 `goto` が `/admin/` の下に解決されるため)。 */
export const E2E_BASE_URL = `http://${E2E_HOST}/admin/`
/** 同一オリジンの判定用(スキーム・ホスト・ポートを含む。`https://` など別スキームの要求を同一オリジンとしない)。 */
export const E2E_ORIGIN = new URL(E2E_BASE_URL).origin

/** Search View の dev サーバー(`npm run dev:search`)。Admin の E2E だけを実行するときも起動する(`webServer` の配列)。 */
export const E2E_SEARCH_PORT = 15174
/**
 * 末尾のスラッシュが要る(相対 `goto` が `/search/` の下に解決されるため)。
 * `/` と末尾スラッシュなしの `/search` は dev サーバーで 302・404 になるので、起動の確認にも使えない。
 */
export const E2E_SEARCH_BASE_URL = `http://localhost:${E2E_SEARCH_PORT}/search/`

/** Chat View の dev サーバー(`npm run dev:chat`)。 */
export const E2E_CHAT_PORT = 15175
export const E2E_CHAT_BASE_URL = `http://localhost:${E2E_CHAT_PORT}/chat/`

/** `/account/`(ログインなど)の dev サーバー(`npm run dev:account`)。 */
export const E2E_ACCOUNT_PORT = 15176
export const E2E_ACCOUNT_BASE_URL = `http://localhost:${E2E_ACCOUNT_PORT}/account/`
