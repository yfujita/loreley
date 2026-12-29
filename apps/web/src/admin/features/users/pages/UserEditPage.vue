<script setup lang="ts">
// U3 ユーザー編集。ユーザー名が変わったら本体を作り直し、前のユーザーの入力を残さない(S4 と同じ)。
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import UserEditView from '@/admin/features/users/components/UserEditView.vue'

const route = useRoute()
const username = computed(() => {
  const param = route.params.username
  return Array.isArray(param) ? param.join('/') : (param ?? '')
})
</script>

<template>
  <UserEditView :key="username" :username="username" />
</template>
