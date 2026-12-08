// Crawler が読む文書を、データソースごとのディレクトリに置く。
//
// ホスト側の `documentsDir`(scripts/run-admin-real-backend-test.sh が tests/integration/admin-real-backend/data を渡す)は、
// Crawler のコンテナに /data/documents として :ro で mount される(deploy/compose/compose.yaml)。
// データソースの `connector_config.root` には、コンテナ内のパスを書く。
//
// 権限は umask に任せず、作るたびに明示的に chmod する。Crawler はホストの利用者とは別の uid(10001)で動くので、
// 読ませたいものは 755 / 644、読ませたくないもの(スキップを起こす文書)は 000 にする。
import { chmodSync, mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

/** Crawler のコンテナ内で、文書ディレクトリが mount される場所(deploy/compose/compose.yaml)。 */
const CONTAINER_DOCUMENTS_ROOT = '/data/documents'

const DIRECTORY_MODE = 0o755

export type SeedDocument = {
  /** ディレクトリ直下のファイル名(Crawler の `external_id` になる) */
  name: string
  content: string
  /** 0o644(読める)か 0o000(Crawler が読めない) */
  mode: number
}

export type SourceDirectory = {
  /** ホスト側のパス */
  hostPath: string
  /** データソースの `connector_config.root` に書く、コンテナ内のパス */
  containerRoot: string
}

/** データソース用のディレクトリを作り、文書を置く。同じ `sourceId` のディレクトリが既にあればエラー(取り違えを防ぐ)。 */
export function createSourceDirectory(
  documentsDir: string,
  sourceId: string,
  documents: readonly SeedDocument[],
): SourceDirectory {
  const hostPath = join(documentsDir, sourceId)
  mkdirSync(hostPath)
  chmodSync(hostPath, DIRECTORY_MODE)
  for (const document of documents) {
    const filePath = join(hostPath, document.name)
    writeFileSync(filePath, document.content)
    chmodSync(filePath, document.mode)
  }
  return { hostPath, containerRoot: `${CONTAINER_DOCUMENTS_ROOT}/${sourceId}` }
}
