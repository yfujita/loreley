<script setup lang="ts">
// 設定スイッチ(DS 4.19。S3・S4 の `follow_symlinks`・`include_hidden`・`obey_robots`): 真偽値の項目用。
// 寸法・色・`role="switch"` は `AutoRefreshSwitch`(DS 4.17)と同じ。違いは、ラベルの右に状態の文字「オン」「オフ(既定)」
// (`aria-hidden`。色・位置と合わせて伝える。値が既定と同じときだけ「(既定)」)、ラベルの下の説明文、`warningValue`(省略時はオン)の
// ときだけ出す警告文。`reason` は変えられない理由。説明文・理由・警告文は `aria-describedby`(`describesState` なら状態の文字も)。
// ラベルを押してもスイッチが切り替わる。
import { computed, useId } from 'vue'

import { mdiAlertOutline } from '@/shared/theme/icons'

const props = withDefaults(
  defineProps<{
    label: string
    /** 説明文(常に出す) */
    help: string
    /** 値が `warningValue` のときだけ出す警告文 */
    warning?: string
    /** 警告文を出す側の値 */
    warningValue?: boolean
    /** 状態の文字を `aria-describedby` に含める(sources v0.4 2.7) */
    describesState?: boolean
    /** 既定の値(状態の文字に「(既定)」を付けるか)。決まった既定がなければ渡さない */
    defaultValue?: boolean
    testid?: string
    disabled?: boolean
    /** 変えられない理由(出すときだけ渡す) */
    reason?: string
  }>(),
  {
    warning: undefined,
    warningValue: true,
    describesState: false,
    // 書かないと、渡さない boolean の prop は false になる。
    defaultValue: undefined,
    testid: undefined,
    disabled: false,
    reason: undefined,
  },
)

const modelValue = defineModel<boolean>({ required: true })

const switchId = useId()
const helpId = computed(() => `${switchId}-help`)
const warningId = computed(() => `${switchId}-warning`)
const stateId = computed(() => `${switchId}-state`)
const reasonId = computed(() => `${switchId}-reason`)
const showsWarning = computed(
  () => modelValue.value === props.warningValue && props.warning !== undefined,
)
const describedBy = computed(() =>
  [
    ...(props.describesState ? [stateId.value] : []),
    helpId.value,
    ...(props.reason !== undefined ? [reasonId.value] : []),
    ...(showsWarning.value ? [warningId.value] : []),
  ].join(' '),
)
const stateText = computed(() => {
  const text = modelValue.value ? 'オン' : 'オフ'
  return modelValue.value === props.defaultValue ? `${text}(既定)` : text
})
</script>

<template>
  <div class="setting-switch">
    <div class="setting-switch__row">
      <v-switch
        :id="switchId"
        v-model="modelValue"
        class="setting-switch__control"
        role="switch"
        color="primary"
        hide-details
        :label="label"
        :disabled="disabled"
        :aria-describedby="describedBy"
        :data-testid="testid"
      />
      <span
        :id="stateId"
        class="setting-switch__state text-caption-sm text-on-surface-variant"
        aria-hidden="true"
        >{{ stateText }}</span
      >
    </div>
    <p :id="helpId" class="text-caption-sm text-on-surface-variant">{{ help }}</p>
    <p v-if="reason !== undefined" :id="reasonId" class="text-caption-sm text-on-surface-variant">
      {{ reason }}
    </p>
    <p v-if="showsWarning" :id="warningId" class="setting-switch__warning text-caption-sm">
      <v-icon :icon="mdiAlertOutline" size="16" />
      <span>{{ warning }}</span>
    </p>
  </div>
</template>

<style scoped>
.setting-switch {
  display: grid;
  gap: 2px;
}
.setting-switch p {
  margin: 0;
}
.setting-switch__row {
  display: flex;
  align-items: center;
  gap: 12px;
}
/* 操作領域は高さ 32px 以上。幅 600px 未満は 44px(DS 4.19) */
.setting-switch__control {
  --v-input-control-height: 32px;
  --v-switch-track-height: 20px;
  --v-switch-thumb-height: 16px;
  --v-switch-thumb-width: 16px;
  flex: 0 1 auto;
}
@media (max-width: 599px) {
  .setting-switch__control {
    --v-input-control-height: 44px;
  }
}
.setting-switch__control :deep(.v-label) {
  font-size: 0.875rem;
  font-weight: 600;
  opacity: 1;
}
/* オフのトラックは line-strong(UI 部品の境界 3:1 以上)、オンは primary。つまみは白(AutoRefreshSwitch と同じ) */
.setting-switch__control :deep(.v-switch__track) {
  min-width: 36px;
  opacity: 1;
  background-color: rgb(var(--v-theme-line-strong));
}
.setting-switch__control :deep(.v-selection-control--dirty .v-switch__track) {
  background-color: rgb(var(--v-theme-primary));
}
.setting-switch__control :deep(.v-switch__thumb) {
  background-color: #fff;
  box-shadow: none;
}
.setting-switch__control :deep(.v-selection-control__input) {
  transform: translateX(-8px);
}
.setting-switch__control :deep(.v-selection-control--dirty .v-selection-control__input) {
  transform: translateX(8px);
}
.setting-switch__warning {
  display: flex;
  gap: 6px;
  align-items: flex-start;
  font-weight: 600;
  color: rgb(var(--v-theme-on-warning-container));
}
.setting-switch__warning :deep(.v-icon) {
  margin-top: 1px;
}
</style>
