// 実バックエンドのスモークテストで使う管理者と、そのログイン状態の置き場所。
// スタックは実行のたびに作り直すので、初期パスワードは compose の既定(scripts/lib/it-common.sh が空に固定する)。
import { fileURLToPath } from 'node:url'

export const ADMIN_USERNAME = 'admin'
export const INITIAL_ADMIN_PASSWORD = 'admin'
/** 初回のパスワード変更後の値(auth.setup.ts)。テスト用のスタックだけで使う。 */
export const ADMIN_PASSWORD = 'loreley-smoke-admin-password'

/**
 * 管理者のセッションの Cookie を保存する `storageState`。準備(auth.setup.ts)が書き、全テストと adminApi が読む。
 * 隠しディレクトリなので、CI が test-results/ を成果物にするときには含まれない。
 */
export const ADMIN_STORAGE_STATE = fileURLToPath(
  new URL('../../../test-results/real-backend/.auth/admin.json', import.meta.url),
)
