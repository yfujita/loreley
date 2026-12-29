// 文字数と制御文字の検査(認証の設計 6.4)。文字数は、サーバー(Python)と同じくコードポイントで数える。

export type TextProblem = 'length' | 'control'

export function findControlCharacterOrLengthProblem(
  value: string,
  minLength: number,
  maxLength: number,
): TextProblem | null {
  const length = [...value].length
  if (length < minLength || length > maxLength) return 'length'
  return /\p{Cc}/u.test(value) ? 'control' : null
}
