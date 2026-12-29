// SPA の外へ、ページごと移る(ログイン・ログアウト・認証の切れたとき)。テストが差し替えられるように、ここに 1 つにする。

/**
 * 履歴を置き換えて移る(「戻る」で、認証の切れた画面とログイン画面を行き来しないように)。
 * それより前の履歴からこの画面がメモリごと復元されたら読み直す(検索結果や会話を残さないため)。
 */
export function leavePage(url: string): void {
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) window.location.reload()
  })
  window.location.replace(url)
}
