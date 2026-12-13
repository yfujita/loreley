// SEP-03 `GET /sources` のフィクスチャ(`source_id` の昇順)。
import type { SearchSourceListResponse } from '@/search/api'

export const sources = {
  /** 削除中・説明あり・説明なし(文書 0 件)の 3 件 */
  list: () =>
    ({
      items: [
        {
          source_id: 'demo-archive',
          connector_type: 'file_system',
          description: '旧システムから移した文書の見本。',
          status: 'deleting',
          document_count: 412,
          last_crawl: null,
          last_completed_at: null,
        },
        {
          source_id: 'demo-handbook',
          connector_type: 'file_system',
          description: '全社共有の規程・手順書の見本。',
          status: 'active',
          document_count: 1284,
          last_crawl: {
            status: 'succeeded',
            started_at: '2026-11-22T18:00:01.020Z',
            finished_at: '2026-11-22T18:10:04.500Z',
          },
          last_completed_at: '2026-11-22T18:10:04.500Z',
        },
        {
          source_id: 'demo-new-source',
          connector_type: 'file_system',
          description: null,
          status: 'active',
          document_count: 0,
          last_crawl: null,
          last_completed_at: null,
        },
      ],
    }) satisfies SearchSourceListResponse,
  /** データソースが未登録 */
  none: () => ({ items: [] }) satisfies SearchSourceListResponse,
}
