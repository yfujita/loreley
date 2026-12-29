// D1 ダッシュボード(AF-18)を実バックエンドで確かめる。api が各コンテナに実際に問い合わせた結果(EP-13)が、
// 画面のタイルに「正常」として出ることを見る(web は api が http://web:80/healthz を確認した結果)。
import { expect, test } from '../support/realBackendTest'

const REQUIRED_COMPONENT_IDS = ['crawler', 'indexer', 'opensearch', 'api', 'web']
// スモークのスタックは任意のコンポーネント(compose.yaml にない)を起動・設定しない。
const OPTIONAL_COMPONENT_IDS = ['opensearch-dashboards', 'embedding', 'llm']
// 起動直後は、Crawler などが healthy でも、api の確認では一時的に「異常」に見えることがある
// (deploy/compose/compose.yaml の冒頭の注記)。
const ALL_NORMAL_TIMEOUT_MS = 60_000

test('ダッシュボードで、必須の 5 コンポーネントが正常、任意の 3 つが未設定と表示される', async ({
  page,
  adminApi,
}) => {
  await page.goto('./')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('ダッシュボード')

  const summary = page.getByTestId('d1-summary')
  // 自動更新(30 秒)を待たず、「更新」を押して取り直しながら、全体が正常になるまで待つ。
  await expect(async () => {
    await page.getByRole('button', { name: '更新', exact: true }).click()
    await expect(summary).toContainText('すべてのコンポーネントが正常です', { timeout: 5_000 })
  }).toPass({ timeout: ALL_NORMAL_TIMEOUT_MS })

  for (const id of REQUIRED_COMPONENT_IDS) {
    const tile = page.getByTestId(`d1-tile-${id}`)
    await expect(tile).toContainText('正常')
    await expect(tile).toContainText(/応答しています · 確認 \d{2}:\d{2}:\d{2}/)
  }
  for (const id of OPTIONAL_COMPONENT_IDS) {
    const tile = page.getByTestId(`d1-tile-${id}`)
    await expect(tile).toContainText('未設定')
    await expect(tile).toContainText('設定されていません(任意)。')
  }
  await expect(page.getByTestId(/^d1-tile-/)).toHaveCount(
    REQUIRED_COMPONENT_IDS.length + OPTIONAL_COMPONENT_IDS.length,
  )
  await expect(page.getByTestId(/^d1-tile-/).filter({ hasText: /異常|判定不能/ })).toHaveCount(0)

  // 画面の表示が、api の判定そのものと一致すること(画面だけの整形で「正常」に見えていないこと)。
  const dashboard = await adminApi.fetchDashboard()
  const stateById = Object.fromEntries(dashboard.components.map((c) => [c.id, c.state]))
  expect(stateById).toEqual({
    ...Object.fromEntries(REQUIRED_COMPONENT_IDS.map((id) => [id, 'normal'])),
    ...Object.fromEntries(OPTIONAL_COMPONENT_IDS.map((id) => [id, 'not_configured'])),
  })
})
