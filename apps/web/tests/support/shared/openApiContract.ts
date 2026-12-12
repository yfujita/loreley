// 応答の形の表(shared/api/responseShape.ts の書き方)と、コミット済みの OpenAPI を突き合わせるテスト用の道具。
// アプリごとの表・OpenAPI のファイル・期待する件数は、各アプリの契約テスト(responseShapes.contract.test.ts)が持つ。
import { readFileSync } from 'node:fs'

import { expect } from 'vitest'

import type { FieldKind, ResponseShape } from '@/shared/api/responseShape'

type Schema = {
  $ref?: string
  type?: string
  anyOf?: Schema[]
  items?: Schema
  properties?: Record<string, Schema>
  required?: string[]
}
type OpenApiDocument = {
  paths: Record<
    string,
    Record<string, { responses: Record<string, { content?: Record<string, { schema: Schema }> }> }>
  >
  components: { schemas: Record<string, Schema> }
}

export function readOpenApiDocument(path: string): OpenApiDocument {
  return JSON.parse(readFileSync(path, 'utf-8')) as OpenApiDocument
}

function deref(document: OpenApiDocument, schema: Schema): Schema {
  if (schema.$ref === undefined) return schema
  const name = schema.$ref.split('/').pop()!
  return document.components.schemas[name]!
}

/** OpenAPI のプロパティの種類を、表の FieldKind の書き方にする(`|null` は anyOf に null があるとき)。 */
function kindOf(document: OpenApiDocument, property: Schema): string {
  const variants = property.anyOf ?? [property]
  const nullable = variants.some((variant) => variant.type === 'null')
  const bases = new Set(
    variants
      .filter((variant) => variant.type !== 'null')
      .map((variant) => {
        const resolved = deref(document, variant)
        if (resolved.type === 'integer' || resolved.type === 'number') return 'number'
        return resolved.type ?? 'unknown'
      }),
  )
  const base = [...bases].join('/')
  return nullable ? `${base}|null` : base
}

function isStringArray(document: OpenApiDocument, property: Schema): boolean {
  return property.type === 'array' && deref(document, property.items!).type === 'string'
}

/**
 * 2xx 応答の本文のスキーマ(`メソッド url` → スキーマ)。複数の 2xx を持つ EP(200・201 など)は、同じ本文型。
 */
export function collectSuccessSchemas(document: OpenApiDocument): Map<string, Schema[]> {
  const result = new Map<string, Schema[]>()
  for (const [path, methods] of Object.entries(document.paths)) {
    for (const [method, operation] of Object.entries(methods)) {
      for (const [status, response] of Object.entries(operation.responses)) {
        if (!status.startsWith('2')) continue
        // 204・205(本文なし)は、Admin・Search の API の契約にない。
        // 宣言されたら、各 client.ts の「204・205 は異常」の前提が崩れる。
        if (status === '204' || status === '205') {
          throw new Error(
            `${method} ${path} が ${status} を宣言しました(client.ts の validateSuccessResponse を見直す)`,
          )
        }
        const schema = response.content?.['application/json']?.schema
        if (schema === undefined)
          throw new Error(`${method} ${path} ${status} に JSON の本文がありません`)
        const key = `${method.toUpperCase()} ${path}`
        result.set(key, [...(result.get(key) ?? []), deref(document, schema)])
      }
    }
  }
  return result
}

function checkFields(
  document: OpenApiDocument,
  where: string,
  spec: Readonly<Record<string, FieldKind>>,
  schemas: Schema[],
): void {
  for (const schema of schemas) {
    for (const [key, kind] of Object.entries(spec)) {
      const property = schema.properties?.[key]
      expect(property, `${where}.${key} が OpenAPI にない`).toBeDefined()
      expect(schema.required ?? [], `${where}.${key} が required でない`).toContain(key)
      // 表の `array` は要素の型を問わないので、要素まで比べるのは表が `string[]` のときだけ。
      const actualKind =
        kind === 'string[]' && isStringArray(document, property!)
          ? 'string[]'
          : kindOf(document, property!)
      expect(actualKind, `${where}.${key} の型・null 許容が OpenAPI と違う`).toBe(kind)
    }
  }
}

/** 配列の項目の、要素のスキーマ(anyOf のときは、すべての型)。 */
function elementSchemas(document: OpenApiDocument, array: Schema): Schema[] {
  const items = array.items!
  return (items.anyOf ?? [items]).map((item) => deref(document, item))
}

/** 1 つの EP の表の項目が、2xx の本文のスキーマの required にあり、型と null 許容が一致することを確かめる。 */
export function expectShapeMatchesSchemas(
  document: OpenApiDocument,
  key: string,
  shape: ResponseShape,
  schemas: Schema[],
): void {
  checkFields(document, key, shape.fields, schemas)
  for (const [field, spec] of Object.entries(shape.nested ?? {})) {
    const objectProperties = schemas.map((schema) => deref(document, schema.properties![field]!))
    checkFields(document, `${key}.${field}`, spec, objectProperties)
  }
  for (const [field, spec] of Object.entries(shape.elements ?? {})) {
    for (const schema of schemas) {
      const array = schema.properties![field]!
      expect(array.type, `${key}.${field} が OpenAPI で配列でない`).toBe('array')
      checkFields(document, `${key}.${field}[]`, spec, elementSchemas(document, array))
    }
  }
}
