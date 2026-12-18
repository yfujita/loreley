<script setup lang="ts">
// `file_system` の取得設定の入力欄(sources 2.3)。取得元のパスは常に表示し、残りは「詳細な取得設定」に入れる。
import { computed } from 'vue'

import FormDisclosure from '@/admin/components/form-parts/FormDisclosure.vue'
import PatternListInput from '@/admin/components/form-parts/PatternListInput.vue'
import SettingSwitch from '@/admin/components/form-parts/SettingSwitch.vue'
import { MAX_PATTERNS } from '@/admin/lib/validation/limits'
import FormField from '@/shared/ui/FormField.vue'

import type { SourceFormState } from '@/admin/features/sources/composables/useSourceForm'
import {
  DEFAULT_EXTENSIONS,
  FILE_SYSTEM_FIELDS,
  PATTERN_SYNTAX_HELP,
  summarizeAdvancedConfig,
  type FileSystemFormConfig,
} from '@/admin/features/sources/form/connectors/fileSystem'
import { FORM_FIELD_IDS } from '@/admin/features/sources/form/fieldIds'

const props = defineProps<{
  form: SourceFormState
  disabled: boolean
}>()

const config = defineModel<FileSystemFormConfig>({ required: true })
const advancedOpen = defineModel<boolean>('advancedOpen', { required: true })

const advancedSummary = computed(() => summarizeAdvancedConfig(config.value))
const includeDisplay = computed(() => props.form.listDisplay('includePatterns'))
const excludeDisplay = computed(() => props.form.listDisplay('excludePatterns'))
</script>

<template>
  <FormField
    :label="FILE_SYSTEM_FIELDS.root.label"
    required
    :input-id="FORM_FIELD_IDS.root"
    :help="FILE_SYSTEM_FIELDS.root.help"
    :error="form.fieldError('root')"
  >
    <template #default="{ inputId, describedBy, invalid }">
      <v-text-field
        :id="inputId"
        v-model="config.root"
        class="source-form__mono"
        autocomplete="off"
        spellcheck="false"
        :placeholder="FILE_SYSTEM_FIELDS.root.placeholder"
        hide-details
        :disabled="disabled"
        :error="invalid"
        :aria-invalid="invalid ? 'true' : undefined"
        :aria-describedby="describedBy"
        :data-testid="FILE_SYSTEM_FIELDS.root.testid"
        @blur="form.touch('root')"
      />
    </template>
  </FormField>

  <FormDisclosure
    v-model:open="advancedOpen"
    title="詳細な取得設定"
    :summary="advancedSummary"
    :testid="FORM_FIELD_IDS.configDetails"
  >
    <div class="file-system-fields__extensions">
      <p class="text-body-strong">既定の拡張子(固定。ここでは変更できません)</p>
      <ul class="file-system-fields__chips">
        <li v-for="extension in DEFAULT_EXTENSIONS" :key="extension" class="text-id">
          {{ extension }}
        </li>
      </ul>
      <p class="text-caption-sm text-on-surface-variant">
        ファイル名の最後の拡張子(大文字小文字は区別しません)で判定します。
      </p>
    </div>

    <PatternListInput
      v-model="config.includePatterns"
      :label="FILE_SYSTEM_FIELDS.includePatterns.label"
      :help="FILE_SYSTEM_FIELDS.includePatterns.help"
      :emphasis="FILE_SYSTEM_FIELDS.includePatterns.emphasis"
      :testid="FILE_SYSTEM_FIELDS.includePatterns.testid"
      :max="MAX_PATTERNS"
      empty-text="パターンはありません(既定の拡張子だけが対象です)"
      :list-error="includeDisplay.list"
      :client-row-errors="includeDisplay.clientRows"
      :server-row-errors="includeDisplay.serverRows"
      :show-all-errors="form.submitted.value"
      :disabled="disabled"
    />
    <PatternListInput
      v-model="config.excludePatterns"
      :label="FILE_SYSTEM_FIELDS.excludePatterns.label"
      :help="FILE_SYSTEM_FIELDS.excludePatterns.help"
      :emphasis="FILE_SYSTEM_FIELDS.excludePatterns.emphasis"
      :testid="FILE_SYSTEM_FIELDS.excludePatterns.testid"
      :max="MAX_PATTERNS"
      empty-text="除外するパターンはありません"
      :list-error="excludeDisplay.list"
      :client-row-errors="excludeDisplay.clientRows"
      :server-row-errors="excludeDisplay.serverRows"
      :show-all-errors="form.submitted.value"
      :disabled="disabled"
    />

    <details class="source-form__syntax file-system-fields__syntax">
      <summary>パターンの書き方と例</summary>
      <ul>
        <li v-for="rule in PATTERN_SYNTAX_HELP.rules" :key="rule">{{ rule }}</li>
        <li>
          例:
          <code v-for="example in PATTERN_SYNTAX_HELP.examples" :key="example" class="text-id">{{
            example
          }}</code>
        </li>
        <li>{{ PATTERN_SYNTAX_HELP.note }}</li>
      </ul>
    </details>

    <SettingSwitch
      v-model="config.followSymlinks"
      :label="FILE_SYSTEM_FIELDS.followSymlinks.label"
      :help="FILE_SYSTEM_FIELDS.followSymlinks.help"
      :warning="FILE_SYSTEM_FIELDS.followSymlinks.warning"
      :default-value="false"
      :testid="FILE_SYSTEM_FIELDS.followSymlinks.testid"
      :disabled="disabled"
    />
    <SettingSwitch
      v-model="config.includeHidden"
      :label="FILE_SYSTEM_FIELDS.includeHidden.label"
      :help="FILE_SYSTEM_FIELDS.includeHidden.help"
      :warning="FILE_SYSTEM_FIELDS.includeHidden.warning"
      :default-value="false"
      :testid="FILE_SYSTEM_FIELDS.includeHidden.testid"
      :disabled="disabled"
    />
  </FormDisclosure>
</template>

<style scoped>
.file-system-fields__extensions {
  display: grid;
  gap: 4px;
}
.file-system-fields__extensions p {
  margin: 0;
}
.file-system-fields__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.file-system-fields__chips li {
  padding: 0 8px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 4px;
  background: rgb(var(--v-theme-surface-variant));
}
.file-system-fields__syntax ul {
  margin: 4px 0 0;
  padding-left: 20px;
}
.file-system-fields__syntax code {
  margin-right: 8px;
}
</style>
