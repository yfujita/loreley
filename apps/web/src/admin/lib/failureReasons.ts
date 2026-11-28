// ジョブの失敗理由コードの日本語表記(jobs 2.5。コードの名称は上流設計の案。CA-P-10)。
// S2 の「直近のジョブ」(1 行)と J2 の失敗アラートの見出しが使う。features どうしは import できない(R8)ので `lib` に置く。
// 未知のコードは「失敗しました(コード)」にする(コードの一覧は案で、増えても画面が壊れないようにする。B 5.2)。

const FAILURE_REASON_HEADLINES: Readonly<Record<string, string>> = {
  config_invalid: '設定が正しくありません',
  enumeration_failed: '取得元の文書を列挙できませんでした',
  indexer_unavailable: 'Indexer に接続できませんでした',
  indexer_rejected: 'Indexer が要求を受け付けませんでした',
  external_id_collision: '文書の識別子が衝突しました',
  enumeration_too_large: '列挙した文書数が上限を超えました',
  skip_limit_exceeded: '読めない文書が連続して上限に達しました',
  conflict_unresolved: '書き込みの競合が解消しませんでした',
  lock_lost: '実行権(ロック)を失いました',
  document_id_mismatch: '文書 ID が一致しません',
  maintenance: 'メンテナンス中のため実行できませんでした',
  finish_notice_failed: '終了通知を送れませんでした',
  internal_error: '想定外のエラー',
  store_unavailable: 'データの保存先に書き込めませんでした',
  crawler_restart: 'Crawler の再起動により中断されました',
  lock_released: 'ロックの解放により失敗扱いになりました(リース切れ)',
}

/** 失敗理由コードの見出し。コードが読めない(null)ときは null、未知のコードは「失敗しました(コード)」。 */
export function failureReasonHeadline(code: string | null | undefined): string | null {
  if (code === null || code === undefined || code === '') return null
  return Object.hasOwn(FAILURE_REASON_HEADLINES, code)
    ? (FAILURE_REASON_HEADLINES[code] ?? null)
    : `失敗しました(${code})`
}
