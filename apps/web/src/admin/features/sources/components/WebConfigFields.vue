<script setup lang="ts">
// `web` の取得設定の入力欄(sources v0.4 2.3・2.7)。起点の URL だけを常に表示し、残りは「詳細な取得設定」に入れる。
import { computed } from 'vue'

import FormDisclosure from '@/admin/components/form-parts/FormDisclosure.vue'
import PatternListInput from '@/admin/components/form-parts/PatternListInput.vue'
import SettingSwitch from '@/admin/components/form-parts/SettingSwitch.vue'
import { MAX_URL_BYTES, URL_BYTES_NOTICE_THRESHOLD } from '@/admin/lib/validation/limits'
import FormField from '@/shared/ui/FormField.vue'
import PageAlert from '@/shared/ui/PageAlert.vue'

import HelpText from '@/admin/features/sources/components/HelpText.vue'
import WebOperationNotes from '@/admin/features/sources/components/WebOperationNotes.vue'
import WebScopeHelp from '@/admin/features/sources/components/WebScopeHelp.vue'
import type { SourceFormState } from '@/admin/features/sources/composables/useSourceForm'
import {
  ROBOTS_OFF_SUMMARY,
  summarizeWebAdvancedConfig,
  WEB_FIELDS,
  type WebFormConfig,
} from '@/admin/features/sources/form/connectors/web'
import { WEB_NOTICE } from '@/admin/features/sources/form/connectors/webHelp'
import { FORM_FIELD_IDS } from '@/admin/features/sources/form/fieldIds'

defineProps<{
  form: SourceFormState
  disabled: boolean
}>()

const config = defineModel<WebFormConfig>({ required: true })
const advancedOpen = defineModel<boolean>('advancedOpen', { required: true })

const advancedSummary = computed(() => summarizeWebAdvancedConfig(config.value))

const SCOPE_LISTS = ['includePrefixes', 'excludePrefixes', 'loginUrlPrefixes'] as const
const NUMBER_FIELDS = [
  { key: 'requestIntervalSeconds', inputmode: 'decimal' },
  { key: 'maxPages', inputmode: 'numeric' },
] as const
const URL_BYTE_NOTICE = { max: MAX_URL_BYTES, threshold: URL_BYTES_NOTICE_THRESHOLD }

const unitId = (testid: string) => `${testid}-unit`
</script>

<template>
  <div role="note" data-testid="source-form-web-notice">
    <PageAlert type="info">
      <p>
        <strong>{{ WEB_NOTICE.lead }}</strong>{{ WEB_NOTICE.body }}
      </p>
    </PageAlert>
  </div>

  <PatternListInput
    v-model="config.startUrls"
    required
    add-label="URL を追加"
    :label="WEB_FIELDS.startUrls.label"
    :placeholder="WEB_FIELDS.startUrls.placeholder"
    :testid="WEB_FIELDS.startUrls.testid"
    :max="WEB_FIELDS.startUrls.maxItems"
    :empty-text="WEB_FIELDS.startUrls.emptyText"
    :byte-notice="URL_BYTE_NOTICE"
    trims-whitespace
    :list-error="form.listDisplay('startUrls').list"
    :client-row-errors="form.listDisplay('startUrls').clientRows"
    :server-row-errors="form.listDisplay('startUrls').serverRows"
    :show-all-errors="form.submitted.value"
    :disabled="disabled"
  >
    <template #help><HelpText :segments="WEB_FIELDS.startUrls.help" /></template>
  </PatternListInput>

  <WebScopeHelp />

  <FormDisclosure
    v-model:open="advancedOpen"
    title="詳細な取得設定"
    :summary="advancedSummary"
    :summary-warning="config.obeyRobots ? undefined : ROBOTS_OFF_SUMMARY"
    :testid="FORM_FIELD_IDS.configDetails"
  >
    <div class="web-fields__group">
      <h3 class="web-fields__heading">範囲</h3>
      <PatternListInput
        v-for="list in SCOPE_LISTS"
        :key="list"
        v-model="config[list]"
        add-label="URL を追加"
        :label="WEB_FIELDS[list].label"
        :placeholder="WEB_FIELDS[list].placeholder"
        :testid="WEB_FIELDS[list].testid"
        :max="WEB_FIELDS[list].maxItems"
        :empty-text="WEB_FIELDS[list].emptyText"
        :byte-notice="URL_BYTE_NOTICE"
        trims-whitespace
        :list-error="form.listDisplay(list).list"
        :client-row-errors="form.listDisplay(list).clientRows"
        :server-row-errors="form.listDisplay(list).serverRows"
        :show-all-errors="form.submitted.value"
        :disabled="disabled"
      >
        <template #help><HelpText :segments="WEB_FIELDS[list].help" /></template>
      </PatternListInput>
    </div>

    <div class="web-fields__group">
      <h3 class="web-fields__heading">巡回の速さと上限</h3>
      <FormField
        v-for="{ key, inputmode } in NUMBER_FIELDS"
        :key="key"
        :label="WEB_FIELDS[key].label"
        :input-id="FORM_FIELD_IDS[key]"
        :error="form.fieldError(key)"
      >
        <template #help><HelpText :segments="WEB_FIELDS[key].help" /></template>
        <template #default="{ inputId, describedBy, invalid }">
          <div class="source-form__affix web-fields__number">
            <v-text-field
              :id="inputId"
              v-model="config[key]"
              :inputmode="inputmode"
              autocomplete="off"
              hide-details
              :disabled="disabled"
              :error="invalid"
              :aria-invalid="invalid ? 'true' : undefined"
              :aria-describedby="`${describedBy} ${unitId(WEB_FIELDS[key].testid)}`"
              :data-testid="WEB_FIELDS[key].testid"
              @blur="form.touch(key)"
            />
            <span
              :id="unitId(WEB_FIELDS[key].testid)"
              class="source-form__suffix"
              aria-hidden="true"
              >{{ WEB_FIELDS[key].unit }}</span
            >
          </div>
        </template>
      </FormField>
    </div>

    <div class="web-fields__group">
      <h3 class="web-fields__heading">robots.txt</h3>
      <SettingSwitch
        v-model="config.obeyRobots"
        :label="WEB_FIELDS.obeyRobots.label"
        :help="WEB_FIELDS.obeyRobots.help"
        :warning="WEB_FIELDS.obeyRobots.warning"
        :warning-value="false"
        describes-state
        :default-value="true"
        :testid="WEB_FIELDS.obeyRobots.testid"
        :disabled="disabled"
      />
    </div>
  </FormDisclosure>

  <WebOperationNotes />
</template>

<style scoped>
.web-fields__group {
  display: grid;
  gap: 16px;
}
.web-fields__heading {
  margin: 0;
  padding-bottom: 4px;
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1.5;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.web-fields__number :deep(.v-input) {
  max-width: 160px;
}
</style>
