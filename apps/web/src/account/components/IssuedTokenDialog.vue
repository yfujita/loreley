<script setup lang="ts">
// 発行した直後だけ、トークンと Claude Code の登録コマンドを示す(認証の画面仕様 3.3)。閉じると二度と出ない。
import { computed } from 'vue'

import type { IssuedToken } from '@/account/api'
import CopyField from '@/account/components/CopyField.vue'
import { claudeMcpCommand } from '@/account/lib/tokenRules'
import ConfirmDialog from '@/shared/ui/confirm-dialog/ConfirmDialog.vue'
import PageAlert from '@/shared/ui/PageAlert.vue'

const props = defineProps<{ issued: IssuedToken | null }>()
const emit = defineEmits<{ close: [] }>()

const command = computed(() =>
  props.issued === null ? '' : claudeMcpCommand(window.location, props.issued.token),
)
</script>

<template>
  <ConfirmDialog
    :model-value="issued !== null"
    level="confirm-warning"
    title="API トークンを発行しました"
    execute-label=""
    cancel-label="閉じる"
    hide-execute
    testid="dlg-token-issued"
    @cancel="emit('close')"
  >
    <!-- 閉じた後の DOM にトークンを残さないよう、値があるときだけ描く。 -->
    <template v-if="issued !== null">
      <PageAlert type="warning" title="トークンを表示するのは今だけです">
        <p>閉じる前にコピーして、安全な場所に保存してください。</p>
      </PageAlert>
      <CopyField label="トークン" input-id="a3-issued-token" :value="issued.token" />
      <CopyField
        label="Claude Code への登録コマンド"
        input-id="a3-issued-command"
        :value="command"
        help="URL は環境によって違うことがあります。つながらないときは、管理者に確認してください。"
        multiline
      />
    </template>
  </ConfirmDialog>
</template>
