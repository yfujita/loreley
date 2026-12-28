// データソースの絞り込みの部品(`shared/ui`)のテスト用の一覧。
import type { SourceOption } from '@/shared/lib/sourceFilter'

/** 削除中・説明あり・説明なし(文書 0 件)の 3 件 */
export const sourceOptions = (): SourceOption[] => [
  {
    source_id: 'demo-archive',
    status: 'deleting',
    description: '旧システムから移した文書の見本。',
    document_count: 412,
  },
  {
    source_id: 'demo-handbook',
    status: 'active',
    description: '全社共有の規程・手順書の見本。',
    document_count: 1284,
  },
  { source_id: 'demo-new-source', status: 'active', description: null, document_count: 0 },
]
