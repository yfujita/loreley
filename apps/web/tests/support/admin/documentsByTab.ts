// X1 の EP-11 のモック応答を、`tab` のクエリで出し分ける(Playwright 用。E2E の spec・全画面の一覧で共有する)。
import { jsonResponse, type MockResponse } from './apiErrors'
import { documents } from './fixtures/documents'
import type { MockedRequest } from './mockApi'

/** `skipped` は、ページングなどのために別の応答へ差し替えられる。 */
export function documentsByTab(
  request: MockedRequest,
  skipped: unknown = documents.skipped(),
): MockResponse {
  const responses: Record<string, unknown> = {
    skipped,
    extract_failed: documents.extractFailed(),
    oversize: documents.oversize(),
    summary_pending: documents.summaryPending(),
  }
  return jsonResponse(responses[request.searchParams.get('tab') ?? 'skipped'])
}
