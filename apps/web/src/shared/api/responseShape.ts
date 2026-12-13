// 2xx 応答の最小限の形の検査の仕組み(E 5.3・SFE 12.1)。表(EP ごとの形)は各 API が持つ(Admin は admin/api/responseShapes.ts)。
//
// 検査するのは、画面の描画と操作の成功判定に使う項目だけ。全項目の厳密な検証(スキーマの完全な検証)ではない。
// 値は検査しても、診断・エラーメッセージには含めない。

/** 項目の種類。`string[]` は全要素が文字列の配列。`|null` は「キーが必ずあり、値は null でもよい」。 */
export type FieldKind =
  'string' | 'number' | 'boolean' | 'object' | 'array' | 'string[]' | 'string|null' | 'number|null'

type FieldSpec = Readonly<Record<string, FieldKind>>

export type ResponseShape = {
  /** 最上位の項目 */
  fields: FieldSpec
  /** 配列の項目ごとの、各要素(オブジェクト)の項目 */
  elements?: Readonly<Record<string, FieldSpec>>
  /** オブジェクトの項目ごとの、その中の項目 */
  nested?: Readonly<Record<string, FieldSpec>>
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function matchesKind(value: unknown, kind: FieldKind): boolean {
  const [base, nullable] = kind.split('|') as [string, string | undefined]
  if (value === null) return nullable === 'null'
  switch (base) {
    case 'string':
      return typeof value === 'string'
    case 'number':
      return typeof value === 'number' && Number.isFinite(value)
    case 'boolean':
      return typeof value === 'boolean'
    case 'object':
      return isRecord(value)
    case 'array':
      return Array.isArray(value)
    case 'string[]':
      return Array.isArray(value) && value.every((item) => typeof item === 'string')
    default:
      return false
  }
}

function findFieldProblem(
  record: Record<string, unknown>,
  spec: FieldSpec,
  path: string,
): string | null {
  for (const [key, kind] of Object.entries(spec)) {
    const at = path === '' ? key : `${path}.${key}`
    if (!Object.hasOwn(record, key)) return `${at} がありません(期待: ${kind})`
    if (!matchesKind(record[key], kind)) return `${at} の型が違います(期待: ${kind})`
  }
  return null
}

/** 本文(パース済みの JSON)が表の形を満たさないとき、最初の問題を返す(値は含めない)。満たせば null。 */
export function findShapeProblem(shape: ResponseShape, data: unknown): string | null {
  if (!isRecord(data)) return '本文が JSON のオブジェクトではありません'

  const top = findFieldProblem(data, shape.fields, '')
  if (top !== null) return top

  for (const [key, spec] of Object.entries(shape.nested ?? {})) {
    const nested = data[key]
    if (!isRecord(nested)) return `${key} がオブジェクトではありません`
    const problem = findFieldProblem(nested, spec, key)
    if (problem !== null) return problem
  }

  for (const [key, spec] of Object.entries(shape.elements ?? {})) {
    const items = data[key]
    if (!Array.isArray(items)) return `${key} が配列ではありません`
    for (const [index, item] of items.entries()) {
      if (!isRecord(item)) return `${key}[${index}] がオブジェクトではありません`
      const problem = findFieldProblem(item, spec, `${key}[${index}]`)
      if (problem !== null) return problem
    }
  }
  return null
}

/** 2xx の応答の形が表と合わないとき(または想定外の 204・205)に、response interceptor が投げる。 */
export class ResponseShapeError extends Error {
  constructor(problem: string) {
    super(`unexpected response: ${problem}`)
    this.name = 'ResponseShapeError'
  }
}
