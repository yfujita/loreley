// タイムアウト付きの fetch(E 5.3。Admin と Search の API クライアントが共有する。SFE 12.1)。
// タイムアウトの値は API ごとに違うので、呼び出し側が「メソッド → 値」の関数で渡す。

/** リクエストのメソッド(`GET` など)から、タイムアウト(ミリ秒)を返す。 */
export type TimeoutMsForMethod = (method: string) => number

/** 生成クライアントの `fetch` に渡す関数の形。 */
export type FetchFunction = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>

// 本文を持てないステータス。`new Response(body, { status })` は、これらに本文を渡すと TypeError になる。
const NULL_BODY_STATUSES: ReadonlySet<number> = new Set([101, 204, 205, 304])

/**
 * タイムアウト付きの fetch を作る。時間切れの対象は、ヘッダー受信までではなく**本文の取得完了まで**(E 5.3)。
 *
 * `fetch` の Promise はヘッダーを受信した時点で解決し、生成クライアントはその後に本文を読む。
 * ヘッダー受信でタイマーを止めると、本文の受信が途中で止まったときに時間切れが働かない。
 * そのためここで本文を読み切ってから、読み終えた内容の Response を返す。
 *
 * - 時間切れ: `TimeoutError`(DOMException)で拒否する → normalizeFetchError が `timeout` にする
 * - 利用者側の中断(Query の破棄・キャンセルで `request.signal` が中断): そのままの理由(通常は `AbortError`)で拒否する
 * - `AbortSignal.any` は使わない(対応下限の Safari 16.4 で使えない可能性。FARC-U-22)。自前の AbortController に伝える
 *
 * fetch 本体は呼び出しのたびに `globalThis.fetch` を引く(テストが差し替えられるように。F 7.1)。
 */
export function createFetchWithTimeout(timeoutMsFor: TimeoutMsForMethod): FetchFunction {
  return async function fetchWithTimeout(input, init) {
    // 生成クライアントは常に Request を渡す。`Request` 以外・init つきのときだけ作り直す。
    const request =
      input instanceof Request && init === undefined ? input : new Request(input, init)
    const controller = new AbortController()
    const { signal } = controller

    // 実際の fetch が中断に応じない場合(差し替えなど)でも、中断した時点で必ず拒否されるようにする。
    const rejectedOnAbort = new Promise<never>((_resolve, reject) => {
      signal.addEventListener('abort', () => reject(signal.reason), { once: true })
    })
    // 競争に負けた側が、後から未処理の拒否にならないようにする。
    rejectedOnAbort.catch(() => {})

    const callerSignal = request.signal
    const forwardCallerAbort = () => controller.abort(callerSignal.reason)
    if (callerSignal.aborted) {
      forwardCallerAbort()
    } else {
      callerSignal.addEventListener('abort', forwardCallerAbort, { once: true })
    }

    const timer = window.setTimeout(
      () => controller.abort(new DOMException('The request timed out.', 'TimeoutError')),
      timeoutMsFor(request.method),
    )

    try {
      // すでに中断されていれば、リクエストを送らない。
      signal.throwIfAborted()
      const response = await Promise.race([globalThis.fetch(request, { signal }), rejectedOnAbort])
      const body = NULL_BODY_STATUSES.has(response.status)
        ? null
        : await Promise.race([response.arrayBuffer(), rejectedOnAbort])
      // `content-length` は外す。本文は読み切って(デコード済みで)渡すので、元の値(圧縮後の長さ・`0`)は不正確で、
      // `0` が残ると生成クライアントが 2xx の本文を読まず・検証せずに `{}` を成功として返してしまう(validateResponseBody)。
      const headers = new Headers(response.headers)
      headers.delete('content-length')
      return new Response(body, {
        status: response.status,
        statusText: response.statusText,
        headers,
      })
    } finally {
      window.clearTimeout(timer)
      callerSignal.removeEventListener('abort', forwardCallerAbort)
    }
  }
}
