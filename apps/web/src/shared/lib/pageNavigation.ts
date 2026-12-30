// SPA の外へのページごとの移動(ログイン・ログアウト・認証の切れたとき)と、戻ってきたときの扱い。
// テストが差し替えられるように、ここに 1 つにする。

/** 履歴を置き換えて移る(「戻る」で、認証の切れた画面とログイン画面を行き来しないように)。 */
export function leavePage(url: string): void {
  window.location.replace(url)
}

/**
 * この画面の内容(会話・検索結果・キャッシュ)を捨てて、同じパスを読み直す。利用者が替わったときに使う。
 * クエリ(検索語など)は前の利用者のものなので、引き継がない。読み直すと開けない利用者になったときは、`url` で
 * 移り先を指定する。
 * `replace()` は、新しい応答が届くまで今の画面を表示し続けるので、先に本文を隠す。
 */
export function discardPage(url: string = window.location.pathname): void {
  document.body.style.display = 'none'
  window.location.replace(url)
}

/**
 * この画面が「戻る」「進む」でメモリごと復元(bfcache)されたら、読み直す。各アプリが起動時に 1 回呼ぶ。
 * どの経路でこの画面を離れても、ログアウトの後に前の利用者の検索結果や会話が現れないようにするため。
 * クエリは残す: 履歴をたどる通常の操作で、同じ利用者が検索の結果に戻れるように。
 */
export function reloadWhenRestoredFromHistory(): void {
  // `reload()` は、新しい応答が届くまで今の画面を表示し続けるので、メモリに残す前に本文を隠しておく。
  // 隠した画面に戻るのは、下で読み直すときだけ。
  window.addEventListener('pagehide', (event) => {
    if (event.persisted) document.body.style.display = 'none'
  })
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) window.location.reload()
  })
}
