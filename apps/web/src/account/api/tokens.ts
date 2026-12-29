// AU-05〜07 API トークン(認証の設計 6.2)。型は手で書く。
import { requestAuthApi } from '@/shared/api/authApi'
import type { ResponseShape } from '@/shared/api/responseShape'

export type ApiToken = {
  token_id: string
  name: string
  created_at: string
  expires_at: string
}

/** `token` が返るのは、発行の応答だけ。 */
export type IssuedToken = ApiToken & { token: string }

const TOKEN_FIELDS = {
  token_id: 'string',
  name: 'string',
  created_at: 'string',
  expires_at: 'string',
} as const

const TOKEN_LIST_SHAPE: ResponseShape = {
  fields: { items: 'array' },
  elements: { items: TOKEN_FIELDS },
}

const ISSUED_TOKEN_SHAPE: ResponseShape = { fields: { ...TOKEN_FIELDS, token: 'string' } }

/** 自分の有効なトークン(作成日時の降順)。 */
export async function listTokens(): Promise<ApiToken[]> {
  const body = await requestAuthApi({ method: 'GET', path: '/tokens', shape: TOKEN_LIST_SHAPE })
  return (body as { items: ApiToken[] }).items
}

export async function issueToken(name: string, expiresInDays: number): Promise<IssuedToken> {
  const body = await requestAuthApi({
    method: 'POST',
    path: '/tokens',
    body: { name, expires_in_days: expiresInDays },
    shape: ISSUED_TOKEN_SHAPE,
  })
  return body as IssuedToken
}

export async function deleteToken(tokenId: string): Promise<void> {
  await requestAuthApi({ method: 'DELETE', path: `/tokens/${encodeURIComponent(tokenId)}` })
}
