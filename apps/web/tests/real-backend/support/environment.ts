// 実バックエンドのスモークテストの実行環境。scripts/run-admin-real-backend-test.sh が付ける環境変数を読み、
// 誤った接続先で動かないことを確かめる(Playwright の設定と fixture が使う)。
//
// テストはデータソースの登録やクロールを実行するので、開発用のスタック(同じ 8090)や、`--keep` で残した
// スタックに誤って向けると、そのデータを書き換えてしまう。環境変数が残っているだけでは足りないので、
// スクリプトの実行中であること(排他ロックの保持者がそのスクリプト)まで確かめ、スクリプト経由の実行に限る。
import { readFileSync, realpathSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

/** ブラウザと準備用の Admin API の接続先(web の Nginx)。スクリプトが 8090 に固定する。 */
export const REAL_BACKEND_ORIGIN = 'http://127.0.0.1:8090'

const RUNNER_SCRIPT = 'scripts/run-admin-real-backend-test.sh'
/** スクリプトがロックの保持者の情報(owner)に書く名前(scripts/lib/it-common.sh の IT_SCRIPT_NAME)。 */
const RUNNER_SCRIPT_NAME = 'run-admin-real-backend-test'
const REPOSITORY_ROOT = fileURLToPath(new URL('../../../../../', import.meta.url))
const EXPECTED_DOCUMENTS_DIR = join(REPOSITORY_ROOT, 'tests/integration/admin-real-backend/data')

const ENV_NAMES = {
  baseUrl: 'LORELEY_REAL_BACKEND_BASE_URL',
  documentsDir: 'LORELEY_REAL_BACKEND_DOCUMENTS_DIR',
  cronTimezone: 'LORELEY_REAL_BACKEND_CRON_TIMEZONE',
  runnerPid: 'LORELEY_REAL_BACKEND_RUNNER_PID',
} as const

export type RealBackendEnvironment = {
  /** `http://127.0.0.1:8090`(末尾のスラッシュなし) */
  origin: string
  /** Crawler が読む文書のホスト側のディレクトリ(実パス)。データソースごとのサブディレクトリを作る */
  documentsDir: string
  /** Crawler と api の cron のタイムゾーン(例: Asia/Tokyo) */
  cronTimezone: string
}

function realpathOrNull(path: string): string | null {
  try {
    return realpathSync(path)
  } catch {
    return null
  }
}

/** 排他ロックのディレクトリ(scripts/lib/it-common.sh の IT_LOCK_DIR と同じ規則。TMPDIR の末尾の "/" は除く)。 */
function lockDirectory(): string {
  const tmpBase = process.env.TMPDIR || '/tmp'
  return `${tmpBase.replace(/\/+$/, '')}/loreley-it.lock`
}

/** 環境変数の PID が正の整数で、そのプロセスが存在するか。満たさなければ理由を返す。 */
function runnerProcessProblem(runnerPid: string): string | null {
  if (!/^[1-9][0-9]*$/.test(runnerPid)) {
    return `${ENV_NAMES.runnerPid} が正の整数ではありません: ${runnerPid}`
  }
  // スクリプトが SIGKILL などで強制終了するとロックが残り、owner の照合だけでは通ってしまうので、
  // プロセスの存在も確かめる。シグナル 0 は存在の確認だけで、プロセスには何も送らない。
  // PID が別のプロセスに再利用されている場合までは防げない(ロックの owner との照合と合わせて、誤接続の可能性を下げる)。
  try {
    process.kill(Number(runnerPid), 0)
    return null
  } catch (error) {
    const errorCode = (error as NodeJS.ErrnoException).code
    // EPERM は、プロセスは存在するがシグナルを送る権限がないだけなので、存在するとみなす。
    if (errorCode === 'EPERM') return null
    if (errorCode === 'ESRCH') {
      return `PID ${runnerPid} のプロセスがありません。スクリプトの実行中ではありません(強制終了などで排他ロックが残っている可能性があります)。`
    }
    return `PID ${runnerPid} のプロセスを確かめられません: ${String(error)}`
  }
}

/** ロックの保持者が、指定した PID のこのスクリプトか。読めなければ理由を返す。 */
function lockOwnerProblem(runnerPid: string): string | null {
  const ownerFile = join(lockDirectory(), 'owner')
  let ownerContent: string
  try {
    ownerContent = readFileSync(ownerFile, 'utf8')
  } catch {
    return `排他ロックがありません(${ownerFile})。スクリプトの実行中ではありません。`
  }
  const ownerLines = ownerContent.split('\n')
  const ownedByRunner =
    ownerLines.includes(`pid=${runnerPid}`) && ownerLines.includes(`script=${RUNNER_SCRIPT_NAME}`)
  if (ownedByRunner) return null
  return `排他ロックの保持者が、このスクリプト(PID ${runnerPid})ではありません(${ownerFile})。`
}

/**
 * 環境変数を読み、接続先・文書の置き場所・ロックを確かめる。満たさなければ、理由をまとめて例外にする。
 */
export function readRealBackendEnvironment(): RealBackendEnvironment {
  const values = {
    baseUrl: process.env[ENV_NAMES.baseUrl],
    documentsDir: process.env[ENV_NAMES.documentsDir],
    cronTimezone: process.env[ENV_NAMES.cronTimezone],
    runnerPid: process.env[ENV_NAMES.runnerPid],
  }
  const problems: string[] = []

  const missingNames = (Object.keys(ENV_NAMES) as (keyof typeof ENV_NAMES)[])
    .filter((key) => !values[key])
    .map((key) => ENV_NAMES[key])
  if (missingNames.length > 0) {
    problems.push(`環境変数がありません: ${missingNames.join(', ')}`)
  }

  if (values.baseUrl && values.baseUrl !== REAL_BACKEND_ORIGIN) {
    problems.push(
      `${ENV_NAMES.baseUrl} が ${REAL_BACKEND_ORIGIN} ではありません: ${values.baseUrl}`,
    )
  }

  const documentsDir = values.documentsDir ? realpathOrNull(values.documentsDir) : null
  if (values.documentsDir) {
    const expectedDocumentsDir = realpathOrNull(EXPECTED_DOCUMENTS_DIR)
    if (documentsDir === null || documentsDir !== expectedDocumentsDir) {
      problems.push(
        `${ENV_NAMES.documentsDir} が ${EXPECTED_DOCUMENTS_DIR} ではないか、存在しません: ${values.documentsDir}`,
      )
    }
  }

  if (values.runnerPid) {
    const runnerProblem =
      runnerProcessProblem(values.runnerPid) ?? lockOwnerProblem(values.runnerPid)
    if (runnerProblem !== null) problems.push(runnerProblem)
  }

  // documentsDir と cronTimezone の判定は、problems に記録済みの条件の重複(型を絞るため)。
  if (problems.length > 0 || documentsDir === null || !values.cronTimezone) {
    throw new Error(
      [
        `実バックエンドのスモークテストは ${RUNNER_SCRIPT} から実行してください(リポジトリのルートで実行。絞り込みはスクリプトの引数で行う)。`,
        '開発用のスタックや、--keep で残したスタックに誤って接続しないよう、次を確かめて止めました:',
        ...problems.map((problem) => `  - ${problem}`),
      ].join('\n'),
    )
  }

  return { origin: REAL_BACKEND_ORIGIN, documentsDir, cronTimezone: values.cronTimezone }
}
