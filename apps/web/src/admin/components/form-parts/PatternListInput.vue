<script setup lang="ts">
// パターン一覧入力(DS 4.18。S3・S4 の `include_patterns`・`exclude_patterns` と、`web` の URL の 4 つの一覧):
// 文字列の配列を、1 行 1 項目の入力欄の一覧で編集する。行は「行番号(1 起点)・入力欄(等幅)・削除ボタン」。行の並べ替えはない。
// 値に固有の文言・上限・前後の空白の扱いは props で受ける(省略時はパターンの一覧)。
//
// - 行と配列の添字は 1 対 1(空の行も自動では除かない。サーバーの添字エラー `include_patterns[2]` を該当の行に出すため)
// - 入力欄で Enter はフォームを送信せず、下に新しい行を追加して移る(入力が空のときは何もしない)
// - 追加・削除のあとのフォーカス: 新しい行 / 次の行(なければ前の行・追加ボタン)。結果は `role="status"` で通知する
// - 追加・削除ボタンはマウスで押してもフォーカスを奪わない(`mousedown` の既定動作を止める)。押した時点で入力欄の検証が走ると、
//   出たエラーがボタンを下げて、クリックが効かなくなるため。検証は、その行からフォーカスが外れたときに走る
// - 件数と上限: 「N / 最大 件」。上限に達したら追加ボタンを `aria-disabled`(フォーカスできるまま、押しても何も起きない)
// - フォーカスが外れたときの検証は入力欄だけ。行を追加しただけで何も入力せず Tab で離れたときは、空の行のエラーを出さない
//   (一度でも入力があった行を空にして離れたとき、または送信時(`showAllErrors`)から出す)
// - 前後の空白は注意(エラーにしない)。`holdsUrls` のときは注意を出さず、フォーカスが外れたときに除く
// - `byteNotice.threshold` バイトを超えた行の下に「n / {max} バイト」
// - 入力欄の `aria-describedby` は、バイト数・注記・エラーの id を、表示が変わるたびにまとめて組み立て直す
import { computed, nextTick, ref, watch } from 'vue'

import { formatCount } from '@/shared/lib/number'
import {
  mdiAlertCircleOutline,
  mdiAlertOutline,
  mdiDeleteOutline,
  mdiPlus,
} from '@/shared/theme/icons'
import { MAX_PATTERN_BYTES, PATTERN_BYTES_NOTICE_THRESHOLD } from '@/admin/lib/validation/limits'
import {
  hasSurroundingWhitespace,
  PATTERN_MESSAGES,
  utf8ByteLength,
} from '@/admin/lib/validation/patterns'

const props = withDefaults(
  defineProps<{
    label: string
    /** 説明文(一覧の `aria-describedby`)。太字を含むときは `help` スロットで渡す */
    help?: string
    /** 太字の注意(任意) */
    emphasis?: string | null
    /** `data-testid` と `id` の接頭辞(`source-form-include-patterns` など。行は `-{i}`、追加は `-add`、削除は `-remove-{i}`) */
    testid: string
    /** 最大件数(仮値。画面の定数) */
    max: number
    /** 0 行のときの文 */
    emptyText: string
    /** 一覧の下に出すエラー(添字のない配列のエラー。件数の超過) */
    listError?: string
    /** 行ごとのクライアントの検証のエラー(キーは 0 起点の添字)。触れた行(または `showAllErrors`)だけ出す */
    clientRowErrors?: Record<number, string>
    /** 行ごとのサーバーのエラー。すぐに出す */
    serverRowErrors?: Record<number, string>
    /** 送信を試みた(触れていない行のエラーも出す) */
    showAllErrors?: boolean
    disabled?: boolean
    /** 必須の項目(ラベルの横に「必須」。省略時は「任意」) */
    required?: boolean
    addLabel?: string
    /** 行の入力欄のプレースホルダー */
    placeholder?: string
    /** 1 行のバイト数の上限と、件数の下に「n / 上限 バイト」を出し始める値 */
    byteNotice?: { max: number; threshold: number }
    /** 値が URL の一覧: 前後の空白を除き、URL 向けのキーボードを出す。省略時は、空白も値の一部 */
    holdsUrls?: boolean
  }>(),
  {
    help: undefined,
    required: false,
    addLabel: 'パターンを追加',
    placeholder: undefined,
    byteNotice: () => ({ max: MAX_PATTERN_BYTES, threshold: PATTERN_BYTES_NOTICE_THRESHOLD }),
    holdsUrls: false,
    emphasis: null,
    listError: undefined,
    clientRowErrors: () => ({}),
    serverRowErrors: () => ({}),
    showAllErrors: false,
    disabled: false,
  },
)

const patterns = defineModel<string[]>({ required: true })

const helpId = computed(() => `${props.testid}-help`)
const listErrorId = computed(() => `${props.testid}-list-error`)
const labelId = computed(() => `${props.testid}-label`)

// 行の同一性(挿入・削除でも、触れた・入力があった印と入力欄の DOM を行に結びつけておく)。
let nextRowKey = 0
const rowKeys = ref<number[]>(patterns.value.map(() => nextRowKey++))
const touchedKeys = new Set<number>()
const filledKeys = new Set<number>(rowKeys.value.filter((_, index) => patterns.value[index] !== ''))
// 触れた印は表示に効くので、変更を再描画に伝える
const touchedVersion = ref(0)

// 外から長さが変わったとき(初期化・親による置換)に、行の同一性を合わせる。
watch(
  () => patterns.value.length,
  (length) => {
    while (rowKeys.value.length < length) rowKeys.value.push(nextRowKey++)
    if (rowKeys.value.length > length) rowKeys.value.length = length
  },
)

const announcement = ref('')
const atLimit = computed(() => patterns.value.length >= props.max)
const countText = computed(() => {
  const count = patterns.value.length
  // 複数行の貼り付けで上限を超えたときは、実際の件数を出す(行数と食い違わせない)
  if (count > props.max) return `${formatCount(count)} / ${formatCount(props.max)} 件(上限超過)`
  return atLimit.value
    ? `${formatCount(props.max)} / ${formatCount(props.max)} 件(上限)`
    : `${formatCount(count)} / ${formatCount(props.max)} 件`
})

const rowInputId = (index: number) => `${props.testid}-${index}`
const addButtonId = computed(() => `${props.testid}-add`)

function rowLabel(index: number): string {
  return `${props.label} ${index + 1} 行目`
}

function visibleRowError(index: number): string | undefined {
  // 触れた印の変更を、この関数の結果に反映させる
  void touchedVersion.value
  const server = props.serverRowErrors[index]
  if (server !== undefined) return server
  const key = rowKeys.value[index]
  const touched = key !== undefined && touchedKeys.has(key)
  return props.showAllErrors || touched ? props.clientRowErrors[index] : undefined
}

function showsByteCount(value: string): boolean {
  return utf8ByteLength(value) > props.byteNotice.threshold
}

function showsWhitespaceWarning(value: string): boolean {
  return !props.holdsUrls && hasSurroundingWhitespace(value)
}

/** 行の入力欄の `aria-describedby`。バイト数・前後の空白の注記・エラーのうち、いま表示しているものだけを結ぶ。 */
function rowDescribedBy(index: number): string | undefined {
  const value = patterns.value[index] ?? ''
  const ids = [
    showsByteCount(value) ? `${rowInputId(index)}-bytes` : null,
    showsWhitespaceWarning(value) ? `${rowInputId(index)}-whitespace` : null,
    visibleRowError(index) !== undefined ? `${rowInputId(index)}-error` : null,
  ].filter((id): id is string => id !== null)
  return ids.length > 0 ? ids.join(' ') : undefined
}

function focusRow(index: number): void {
  void nextTick(() => document.getElementById(rowInputId(index))?.focus())
}

function focusAddButton(): void {
  void nextTick(() => document.getElementById(addButtonId.value)?.focus())
}

/** 追加後の全件数(`defineModel` は、親が値を持つとき更新を親の再描画まで反映しないので、引数で受ける)。 */
function announceAdded(count: number, rowNumber: number, total: number): void {
  const limitNote = total >= props.max ? '。上限に達しました' : ''
  announcement.value =
    count === 1
      ? `${rowNumber} 行目を追加しました(全 ${total} 件${limitNote})`
      : `${count} 行を追加しました(全 ${total} 件${limitNote})`
}

/** 値の配列と、行の同一性(`rowKeys`)を、同時に更新する。 */
function commit(next: string[], nextKeys: number[]): void {
  rowKeys.value = nextKeys
  patterns.value = next
}

function insertRows(atIndex: number, values: readonly string[]): string[] {
  const next = [...patterns.value]
  next.splice(atIndex, 0, ...values)
  const nextKeys = [...rowKeys.value]
  nextKeys.splice(atIndex, 0, ...values.map(() => nextRowKey++))
  commit(next, nextKeys)
  return next
}

function addRow(): void {
  // 上限では何も起きない(`aria-disabled` のボタンの押下)
  if (props.disabled || atLimit.value) return
  const index = patterns.value.length
  const next = insertRows(index, [''])
  announceAdded(1, index + 1, next.length)
  focusRow(index)
}

function removeRow(index: number): void {
  if (props.disabled) return
  // 消す行にフォーカスがあるときは、先に外す。行を消した後に `blur` が発火すると、繰り上がった次の行を「触れた」ことにする
  const removedInput = document.getElementById(rowInputId(index))
  if (removedInput !== null && removedInput === document.activeElement) removedInput.blur()
  const next = [...patterns.value]
  next.splice(index, 1)
  const nextKeys = [...rowKeys.value]
  const [removedKey] = nextKeys.splice(index, 1)
  if (removedKey !== undefined) {
    touchedKeys.delete(removedKey)
    filledKeys.delete(removedKey)
  }
  commit(next, nextKeys)
  announcement.value = `${index + 1} 行目を削除しました(残り ${next.length} 件)`
  if (next.length === 0) focusAddButton()
  // 次の行(なければ前の行)。削除後は次の行が同じ添字になる
  else focusRow(Math.min(index, next.length - 1))
}

function onInput(index: number, value: string): void {
  const key = rowKeys.value[index]
  if (key !== undefined && value !== '') filledKeys.add(key)
  const next = [...patterns.value]
  next[index] = value
  patterns.value = next
}

function onBlur(index: number): void {
  const key = rowKeys.value[index]
  if (key === undefined) return
  const value = patterns.value[index] ?? ''
  if (props.holdsUrls && value !== value.trim()) onInput(index, value.trim())
  // 追加しただけで何も入力していない行は、離れてもエラーを出さない
  if (value !== '' || filledKeys.has(key)) {
    touchedKeys.add(key)
    touchedVersion.value += 1
  }
}

/** Enter。IME の変換の確定(`isComposing`・Safari の `keyCode 229`)は、行の追加にしない。 */
function onEnterKey(event: KeyboardEvent, index: number): void {
  if (event.isComposing || event.keyCode === 229) return
  // フォームの送信にしない
  event.preventDefault()
  onEnter(index)
}

function onEnter(index: number): void {
  // 入力が空のとき・上限のときは何もしない
  if (props.disabled || (patterns.value[index] ?? '') === '' || atLimit.value) return
  const next = insertRows(index + 1, [''])
  announceAdded(1, index + 2, next.length)
  focusRow(index + 1)
}

/** 複数行の貼り付けは、1 行ずつの行に分ける。現在の行が空ならそこから、入力があれば下に足す。 */
function onPaste(event: ClipboardEvent, index: number): void {
  const text = event.clipboardData?.getData('text') ?? ''
  if (!/\r?\n/.test(text)) return
  const lines = text.split(/\r?\n/)
  // 末尾の改行だけの空行は行にしない
  if (lines[lines.length - 1] === '') lines.pop()
  if (lines.length === 0) return

  event.preventDefault()
  const next = [...patterns.value]
  const nextKeys = [...rowKeys.value]
  const replacesCurrentRow = (next[index] ?? '') === ''
  const insertAt = replacesCurrentRow ? index : index + 1
  // 現在の行が空なら、その行(と同一性)を貼り付けの 1 行目に使う
  next.splice(insertAt, replacesCurrentRow ? 1 : 0, ...lines)
  nextKeys.splice(
    insertAt,
    replacesCurrentRow ? 1 : 0,
    ...(replacesCurrentRow && nextKeys[index] !== undefined
      ? [nextKeys[index], ...lines.slice(1).map(() => nextRowKey++)]
      : lines.map(() => nextRowKey++)),
  )
  commit(next, nextKeys)
  // 貼り付けた行は、入力があった行として扱う(空の行を離れたとき、エラーを出す)
  next.forEach((value, rowIndex) => {
    const key = nextKeys[rowIndex]
    if (key !== undefined && value !== '') filledKeys.add(key)
  })
  announceAdded(lines.length, insertAt + 1, next.length)
}
</script>

<template>
  <div
    :id="testid"
    class="pattern-list"
    role="group"
    :aria-labelledby="labelId"
    :aria-describedby="listError !== undefined ? `${helpId} ${listErrorId}` : helpId"
    :data-testid="testid"
  >
    <p :id="labelId" class="text-body-strong pattern-list__label">
      {{ label }}<span v-if="required" class="pattern-list__required">必須</span
      ><span v-else class="pattern-list__optional text-caption-sm" aria-hidden="true">任意</span>
    </p>

    <ol v-if="patterns.length > 0" class="pattern-list__rows" :data-testid="`${testid}-rows`">
      <li v-for="(pattern, index) in patterns" :key="rowKeys[index]" class="pattern-list__row">
        <div class="pattern-list__line">
          <span
            class="pattern-list__number text-caption-sm text-on-surface-variant"
            aria-hidden="true"
            >{{ index + 1 }}</span
          >
          <label class="sr-only" :for="rowInputId(index)">{{ rowLabel(index) }}</label>
          <v-text-field
            :id="rowInputId(index)"
            class="pattern-list__input"
            :model-value="pattern"
            autocomplete="off"
            spellcheck="false"
            :inputmode="holdsUrls ? 'url' : undefined"
            :autocapitalize="holdsUrls ? 'off' : undefined"
            hide-details
            :placeholder="placeholder"
            :disabled="disabled"
            :error="visibleRowError(index) !== undefined"
            :aria-invalid="visibleRowError(index) !== undefined ? 'true' : undefined"
            :aria-describedby="rowDescribedBy(index)"
            :data-testid="`${testid}-${index}`"
            @update:model-value="onInput(index, $event)"
            @blur="onBlur(index)"
            @keydown.enter="onEnterKey($event, index)"
            @paste="onPaste($event, index)"
          />
          <v-btn
            class="pattern-list__remove"
            variant="outlined"
            icon
            :disabled="disabled"
            :aria-label="`${rowLabel(index)}を削除`"
            :data-testid="`${testid}-remove-${index}`"
            @mousedown.prevent
            @click="removeRow(index)"
          >
            <v-icon :icon="mdiDeleteOutline" size="20" />
          </v-btn>
        </div>
        <p
          v-if="showsByteCount(pattern)"
          :id="`${rowInputId(index)}-bytes`"
          class="pattern-list__note text-caption-sm text-on-surface-variant"
        >
          {{ formatCount(utf8ByteLength(pattern)) }} / {{ formatCount(byteNotice.max) }} バイト
        </p>
        <p
          v-if="showsWhitespaceWarning(pattern)"
          :id="`${rowInputId(index)}-whitespace`"
          class="pattern-list__note pattern-list__warning text-caption-sm"
        >
          <v-icon :icon="mdiAlertOutline" size="16" />
          <span>{{ PATTERN_MESSAGES.patternSurroundingWhitespace }}</span>
        </p>
        <p
          v-if="visibleRowError(index) !== undefined"
          :id="`${rowInputId(index)}-error`"
          class="pattern-list__note pattern-list__error text-caption-sm"
        >
          <v-icon :icon="mdiAlertCircleOutline" size="16" />
          <span>{{ visibleRowError(index) }}</span>
        </p>
      </li>
    </ol>
    <p v-else class="pattern-list__empty text-caption-sm text-on-surface-variant">
      {{ emptyText }}
    </p>

    <div class="pattern-list__footer">
      <v-btn
        :id="addButtonId"
        class="pattern-list__add"
        variant="outlined"
        size="small"
        :prepend-icon="mdiPlus"
        :disabled="disabled"
        :aria-disabled="atLimit ? 'true' : undefined"
        :data-testid="addButtonId"
        @mousedown.prevent
        @click="addRow"
      >
        {{ addLabel }}
      </v-btn>
      <span class="text-caption-sm text-on-surface-variant" :data-testid="`${testid}-count`">{{
        countText
      }}</span>
    </div>
    <p v-if="atLimit" class="pattern-list__warning text-caption-sm pattern-list__note">
      <v-icon :icon="mdiAlertOutline" size="16" />
      <span
        >上限の
        {{ formatCount(max) }} 件に達しました。追加するには、不要な行を削除してください。</span
      >
    </p>
    <p
      v-if="listError !== undefined"
      :id="listErrorId"
      class="pattern-list__error text-caption-sm pattern-list__note"
    >
      <v-icon :icon="mdiAlertCircleOutline" size="16" />
      <span>{{ listError }}</span>
    </p>

    <p :id="helpId" class="text-caption-sm text-on-surface-variant pattern-list__help">
      <slot name="help">{{ help }}</slot>
    </p>
    <p v-if="emphasis !== null" class="text-caption-sm pattern-list__emphasis">{{ emphasis }}</p>

    <p class="sr-only" role="status">{{ announcement }}</p>
  </div>
</template>

<style scoped>
.pattern-list {
  display: grid;
  gap: 8px;
}
.pattern-list p,
.pattern-list ol {
  margin: 0;
}
.pattern-list__optional {
  margin-left: 8px;
  font-weight: 400;
  color: rgb(var(--v-theme-on-surface-variant));
}
.pattern-list__required {
  display: inline-block;
  margin-left: 8px;
  vertical-align: 1px;
  font-size: 0.75rem;
  font-weight: 600;
  line-height: 1.5;
  padding: 0 6px;
  color: rgb(var(--v-theme-on-surface-variant));
  border: 1px solid rgba(var(--v-border-color), 0.4);
  border-radius: 2px;
}
.pattern-list__rows {
  display: grid;
  gap: 8px;
  padding: 0;
  list-style: none;
}
.pattern-list__row {
  display: grid;
  gap: 4px;
}
.pattern-list__line {
  display: grid;
  grid-template-columns: 20px minmax(0, 1fr) 40px;
  gap: 8px;
  align-items: center;
}
.pattern-list__number {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
/* 長いパターンは欄の中で横にスクロールする(フォームの幅は広げない)。等幅 */
.pattern-list__input :deep(input) {
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  text-overflow: clip;
}
.pattern-list__remove {
  width: 40px;
  height: 40px;
  min-width: 0;
}
.pattern-list__note {
  display: flex;
  gap: 6px;
  align-items: flex-start;
  margin-left: 28px;
}
.pattern-list__note :deep(.v-icon) {
  margin-top: 1px;
}
.pattern-list__error {
  font-weight: 600;
  color: rgb(var(--v-theme-error));
}
.pattern-list__warning {
  font-weight: 600;
  color: rgb(var(--v-theme-on-warning-container));
}
.pattern-list__empty {
  padding: 12px;
  border: 1px dashed rgba(var(--v-border-color), 0.5);
  border-radius: 4px;
}
.pattern-list__footer {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
}
.pattern-list__add[aria-disabled='true'] {
  opacity: 0.6;
  cursor: not-allowed;
}
.pattern-list__emphasis {
  font-weight: 600;
}
/* 幅 600px 未満は、タップ領域を 44px にする(入力欄・削除ボタン・追加ボタン) */
@media (max-width: 599px) {
  .pattern-list__line {
    grid-template-columns: 20px minmax(0, 1fr) 44px;
  }
  .pattern-list__input {
    --v-input-control-height: 44px;
  }
  .pattern-list__remove {
    width: 44px;
    height: 44px;
  }
  .pattern-list__add {
    min-height: 44px;
  }
}
</style>
