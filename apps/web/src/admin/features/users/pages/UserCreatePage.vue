<script setup lang="ts">
// U2 ユーザー登録(認証の画面仕様 5.2)。
import { useRouteTitle } from '@/admin/composables/useRouteTitle'
import { READY_VIEW_STATE } from '@/admin/lib/viewState'
import FormPage from '@/admin/templates/FormPage.vue'

import UserForm from '@/admin/features/users/components/UserForm.vue'

const title = useRouteTitle()
</script>

<template>
  <FormPage :title="title" sectioned :view-state="READY_VIEW_STATE" testid-prefix="u2">
    <UserForm :initial="null" />
  </FormPage>
</template>
