// O1 OpenSearch(AF-17)を実バックエンドで確かめる。クラスタ状態(EP-12)が実際の OpenSearch の値で表示され、
// リクエスト送信(EP-15)で実際の OpenSearch に GET を送って、その応答が表示されること。
import { expect, test } from '../support/realBackendTest'

// クラスタの状態の表示名(design-system 4.1)。単一ノードのスタックは green か yellow になる。
const CLUSTER_STATUS_LABELS: Readonly<Record<string, string>> = {
  green: 'green(正常)',
  yellow: 'yellow(注意)',
}

// scripts/run-admin-real-backend-test.sh が固定する索引名(Store 層の索引)。
const STORE_INDEX_NAMES = ['loreley-jobs', 'loreley-sources']

test('OpenSearch 画面にクラスタ状態と Store 層の索引が表示され、リクエスト送信で GET /_cluster/health の応答が表示される', async ({
  page,
  adminApi,
}) => {
  const cluster = await adminApi.fetchCluster()
  const statusLabel = CLUSTER_STATUS_LABELS[cluster.cluster.status]
  expect(statusLabel, `クラスタの状態 ${cluster.cluster.status}`).toBeDefined()
  const indexNames = cluster.indices.map((index) => index.name)
  expect(indexNames).toEqual(expect.arrayContaining(STORE_INDEX_NAMES))

  await test.step('クラスタ状態タブ: 状態と、名前で絞り込んだ索引', async () => {
    await page.goto('opensearch')
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('OpenSearch')
    await expect(page.getByTestId('o1-summary')).toContainText(statusLabel ?? '')

    const nameBox = page.getByRole('textbox', { name: 'インデックス名' })
    const indexHeaders = page
      .getByTestId('o1-shards')
      .locator('thead th.shard-matrix__index .shard-matrix__index-name')
    for (const name of STORE_INDEX_NAMES) {
      await nameBox.fill(name)
      await expect(indexHeaders).toHaveText([name])
    }
  })

  await test.step('リクエスト送信タブ: GET /_cluster/health の 200 と本文', async () => {
    await page.getByRole('tab', { name: 'リクエスト送信' }).click()
    await expect(page).toHaveURL(/tab=request/)
    await page.getByRole('textbox', { name: 'パス' }).fill('/_cluster/health')

    const responsePromise = page.waitForResponse(
      (response) =>
        response.request().method() === 'POST' &&
        new URL(response.url()).pathname === '/api/admin/v1/opensearch/request',
    )
    await page.getByRole('button', { name: /^実行/ }).click()
    const response = await responsePromise
    // 画面の入力が、そのまま EP-15 の要求として送られたこと(別のパスに送っていても応答だけでは区別できない)。
    expect(response.request().postDataJSON()).toMatchObject({
      method: 'GET',
      path: '/_cluster/health',
    })
    expect(response.status()).toBe(200)
    const sent = (await response.json()) as { status: number; truncated: boolean; body: string }
    expect(sent).toMatchObject({ status: 200, truncated: false })
    // _cluster/health に固有の項目で、実際にその API の応答であることを確かめる(スタックは単一ノード)。
    const healthBody = JSON.parse(sent.body) as { status: string }
    expect(healthBody).toMatchObject({
      cluster_name: cluster.cluster.name,
      number_of_nodes: 1,
      timed_out: false,
    })
    expect(Object.keys(CLUSTER_STATUS_LABELS)).toContain(healthBody.status)

    await expect(page.getByTestId('o1-request-status')).toHaveText('200 成功')
    await expect(page.getByTestId('o1-request-output')).toContainText(
      `"cluster_name": "${cluster.cluster.name}"`,
    )
    await expect(page.getByTestId('o1-request-result')).toContainText('GET /_cluster/health')
    await expect(page.getByTestId('o1-request-truncated')).toHaveCount(0)
  })
})
