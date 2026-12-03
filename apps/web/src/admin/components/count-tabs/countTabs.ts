// `CountTabs` の型と、タブ・パネルの id(DS 4.14)。タブの `aria-controls` と、画面が置くパネルの `id`・`aria-labelledby` を結ぶ。

/** タブ名に添える件数の状態。0 件は `value: 0`(件数が 0 でも「0」を出す)。 */
export type CountTabCount =
  | { kind: 'value'; value: number }
  /** 取得できない(「—」+視覚的に隠した「件数を取得できません」) */
  | { kind: 'unavailable' }
  /** 読み込み中(スケルトン) */
  | { kind: 'loading' }

export type CountTabItem = {
  /** URL に出す値(kebab-case など) */
  id: string
  label: string
  /** タブ名に添える件数。省略すると数字ボックスを出さない(件数のないタブ。O1 のタブ) */
  count?: CountTabCount
}

/** タブの id。 */
export function tabId(idPrefix: string, itemId: string): string {
  return `${idPrefix}-tab-${itemId}`
}

/** パネル(`role="tabpanel"`)の id。タブの `aria-controls` が指す。 */
export function tabPanelId(idPrefix: string): string {
  return `${idPrefix}-panel`
}
