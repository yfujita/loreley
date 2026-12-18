// S3・S4 のフォームの値の組み立て(Vitest 用)。種別ごとの取得設定のうち、指定した種別だけを差し替える。
import type { FileSystemFormConfig } from '@/admin/features/sources/form/connectors/fileSystem'
import {
  emptyConnectorConfigs,
  type ConnectorConfigs,
} from '@/admin/features/sources/form/connectors/registry'
import type { WebFormConfig } from '@/admin/features/sources/form/connectors/web'

export function withFileSystemConfig(overrides: Partial<FileSystemFormConfig>): ConnectorConfigs {
  const configs = emptyConnectorConfigs()
  return { ...configs, file_system: { ...configs.file_system, ...overrides } }
}

export function withWebConfig(overrides: Partial<WebFormConfig>): ConnectorConfigs {
  const configs = emptyConnectorConfigs()
  return { ...configs, web: { ...configs.web, ...overrides } }
}
