<script setup lang="ts" generic="TValue extends string">
// ラジオの組(認証の画面仕様 7 章): `fieldset` + `legend`(見た目は `FormField` のラベル)。
import { useId } from 'vue'

defineProps<{
  legend: string
  options: readonly { value: TValue; label: string; description?: string }[]
  disabled?: boolean
  /** 変えられない理由 */
  reason?: string
  testid?: string
}>()

const value = defineModel<TValue>({ required: true })

const reasonId = useId()
</script>

<template>
  <fieldset
    class="radio-fieldset"
    :aria-describedby="reason !== undefined ? reasonId : undefined"
    :data-testid="testid"
  >
    <legend class="text-body-strong">{{ legend }}</legend>
    <v-radio-group v-model="value" color="primary" hide-details :disabled="disabled">
      <v-radio v-for="option in options" :key="option.value" :value="option.value">
        <template #label>
          <span class="radio-fieldset__label">
            <span class="text-body-strong">{{ option.label }}</span>
            <span
              v-if="option.description !== undefined"
              class="text-caption-sm text-on-surface-variant"
              >{{ option.description }}</span
            >
          </span>
        </template>
      </v-radio>
    </v-radio-group>
    <p v-if="reason !== undefined" :id="reasonId" class="text-caption-sm text-on-surface-variant">
      {{ reason }}
    </p>
  </fieldset>
</template>

<style scoped>
.radio-fieldset {
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}
.radio-fieldset legend {
  padding: 0;
}
.radio-fieldset p {
  margin: 0;
}
.radio-fieldset :deep(.v-selection-control) {
  min-height: 40px;
}
.radio-fieldset__label {
  display: grid;
  gap: 2px;
  padding: 4px 0;
}
@media (max-width: 599px) {
  .radio-fieldset :deep(.v-selection-control) {
    min-height: 44px;
  }
}
</style>
