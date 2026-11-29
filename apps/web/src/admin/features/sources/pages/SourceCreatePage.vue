<script setup lang="ts">
// S3 データソース登録(AF-1。sources 2 章)。空欄で始め、必須項目の既定値は補わない(AF-U-7)。
// 取得する現在値はない(読み込み中・取得失敗の状態を持たない)。cron のタイムゾーンは EP-14 の値(UC-19)で、取得できなくても入力・保存は止めない。
import { useRouteTitle } from '@/admin/composables/useRouteTitle'
import { READY_VIEW_STATE } from '@/admin/lib/viewState'
import FormPage from '@/admin/templates/FormPage.vue'

import SourceForm from '@/admin/features/sources/components/SourceForm.vue'
import { useCronTimezoneState } from '@/admin/features/sources/composables/useCronTimezone'
import { emptySourceFormValues } from '@/admin/features/sources/form/sourceFormModel'

const title = useRouteTitle()
const { isLoading: timezoneLoading, timezone } = useCronTimezoneState()
const initial = emptySourceFormValues()
</script>

<template>
  <FormPage :title="title" sectioned :view-state="READY_VIEW_STATE" testid-prefix="s3">
    <SourceForm
      mode="create"
      :initial="initial"
      :timezone="timezone"
      :timezone-loading="timezoneLoading"
    />
  </FormPage>
</template>
