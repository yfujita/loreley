<script setup lang="ts">
// S2「ロック状態」カード(AF-7。sources 1.5・E 5.10)。`lock.state` を 6 種+確認できない+取得失敗に出し分ける
// (`lockStateView` の写像。J2 のロックカード・DLG-1 の拒否表示と共有)。解放の入口は、止まったロック(リース切れ・孤児)だけ。
// 実行中のジョブのロックは解放できない旨と、「取消」の案内を出す。
import { computed } from 'vue'

import type { Lock } from '@/admin/api'
import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import { formatLeaseExpiry } from '@/admin/lib/leaseExpiry'
import type { LockStateView } from '@/admin/lib/lockStateView'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import {
  mdiCheckCircleOutline,
  mdiClockOutline,
  mdiHelpCircleOutline,
  mdiLockOpenOutline,
  mdiRefresh,
} from '@/shared/theme/icons'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StatusTag from '@/shared/ui/StatusTag.vue'

const props = defineProps<{
  view: LockStateView
  lock: Pick<Lock, 'job'> | null
  /** 「ロックを解放…」を出せるか(ロック状態で決まる。データソースの `status` には依存しない) */
  canRelease: boolean
  /** データソースが削除中か。ロックがなくても、削除が終わるまでクロールは起動できない(案内を変える) */
  deleting?: boolean
}>()

const emit = defineEmits<{ release: []; reload: [] }>()

const job = computed(() => props.lock?.job ?? null)
const linkable = computed(() => props.view.actions.includes('show-job'))
const leaseExpiry = computed(() =>
  formatLeaseExpiry(job.value?.lease_expires_at, {
    expired: props.view.kind === 'lease-expired',
    queued: job.value?.status === 'queued',
  }),
)
// 「リース期限: …」の値。期限なし(実行待ち)は「なし(実行待ち)」にして、「期限」が重ならないようにする。
const leaseExpiryValue = computed(() =>
  leaseExpiry.value.kind === 'none' ? 'なし(実行待ち)' : leaseExpiry.value.text,
)
const jobLocation = computed(() =>
  job.value === null ? null : { name: ROUTE_NAMES.jobDetail, params: { jobId: job.value.job_id } },
)
const showReload = computed(() => props.view.actions.includes('reload'))
</script>

<template>
  <DetailCard title="ロック状態" testid="s2-lock-card">
    <div class="lock-card">
      <!-- ロックなし -->
      <template v-if="view.kind === 'none'">
        <p class="lock-card__headline">
          <v-icon :icon="mdiCheckCircleOutline" color="success" size="20" />ロックはありません
        </p>
        <p class="lock-card__guide">
          {{
            deleting ? '削除が終わるまで、クロールは起動できません。' : 'クロールを起動できます。'
          }}
        </p>
      </template>

      <!-- 実行中・実行待ちのジョブが保持(リース期限内) -->
      <template v-else-if="view.kind === 'held-running' || view.kind === 'held-queued'">
        <p class="lock-card__headline">
          <StatusTag v-if="view.tag !== null" kind="job" :value="view.tag" />{{
            view.kind === 'held-queued' ? 'ジョブが実行待ちです' : 'ジョブが実行中です'
          }}
        </p>
        <p v-if="job !== null">
          ジョブ
          <router-link v-if="linkable && jobLocation" class="text-id" :to="jobLocation">{{
            job.job_id
          }}</router-link>
          <span v-else class="text-id">{{ job.job_id }}</span>
          がロックを保持しています。リース期限: {{ leaseExpiryValue }}
        </p>
        <p class="lock-card__guide">
          実行中のジョブのロックは解放できません。止めるには、ジョブ詳細で「取消」を使います。
        </p>
      </template>

      <!-- 削除ジョブが保持(リース期限内) -->
      <template v-else-if="view.kind === 'held-delete'">
        <p class="lock-card__headline">
          <StatusTag
            v-if="view.tag !== null"
            kind="source"
            value="deleting"
          />削除ジョブがロックを保持しています
        </p>
        <p v-if="job !== null">
          ジョブ
          <router-link v-if="linkable && jobLocation" class="text-id" :to="jobLocation">{{
            job.job_id
          }}</router-link>
          <span v-else class="text-id">{{ job.job_id }}</span>
          (ソース削除)。リース期限: {{ leaseExpiryValue }}
        </p>
        <p class="lock-card__guide">
          削除ジョブのロックは、リース期限内は解放できません。完了を待ってください。
        </p>
      </template>

      <!-- 止まったロック(リース切れ・孤児) -->
      <PageAlert
        v-else-if="view.kind === 'lease-expired'"
        type="warning"
        role="status"
        title="止まったジョブのロックが残っています"
      >
        <p>
          <template v-if="job !== null">
            ジョブ <span class="text-id">{{ job.job_id }}</span> は
          </template>
          <template v-else>ジョブは </template>
          リース期限を過ぎて止まっています。クロールの起動は「ロック保持中」で拒否されます。
        </p>
        <p>リース期限: {{ leaseExpiry.text }}</p>
        <template #actions>
          <v-btn
            v-if="canRelease"
            variant="outlined"
            size="small"
            :prepend-icon="mdiLockOpenOutline"
            @click="emit('release')"
            >ロックを解放…</v-btn
          >
          <v-btn v-if="linkable && jobLocation" variant="text" size="small" :to="jobLocation"
            >ジョブを表示</v-btn
          >
        </template>
      </PageAlert>
      <PageAlert
        v-else-if="view.kind === 'orphan'"
        type="warning"
        role="status"
        title="動いているジョブのないロックが残っています(孤児ロック)"
      >
        <p>
          対応するジョブ記録がない、またはジョブが終了済みです。クロールの起動は「ロック保持中」で拒否されます。
        </p>
        <template v-if="canRelease" #actions>
          <v-btn
            variant="outlined"
            size="small"
            :prepend-icon="mdiLockOpenOutline"
            @click="emit('release')"
            >ロックを解放…</v-btn
          >
        </template>
      </PageAlert>

      <!-- 取得直後(受付の途中の可能性) -->
      <template v-else-if="view.kind === 'just-acquired'">
        <p class="lock-card__headline">
          <v-icon :icon="mdiClockOutline" color="warning" size="20" />ロックを取得した直後です
        </p>
        <p class="lock-card__guide">
          受付の途中の可能性があるため、解放できません。しばらくしてから再読み込みしてください。
        </p>
      </template>

      <!-- 確認できない・取得失敗 -->
      <template v-else-if="view.kind === 'unknown'">
        <p class="lock-card__headline">
          <v-icon
            :icon="mdiHelpCircleOutline"
            color="warning"
            size="20"
          />ロック状態を確認できません
        </p>
        <p class="lock-card__guide">
          ロックの状態を判定できませんでした。しばらくしてから再読み込みしてください。
        </p>
      </template>
      <template v-else>
        <p class="lock-card__headline">
          <v-icon
            :icon="mdiHelpCircleOutline"
            color="warning"
            size="20"
          />ロック状態を取得できません
        </p>
        <p class="lock-card__guide">しばらくしてから再読み込みしてください。</p>
      </template>

      <div v-if="linkable && jobLocation && view.kind !== 'lease-expired'">
        <v-btn variant="outlined" size="small" :to="jobLocation">ジョブを表示</v-btn>
      </div>
      <div v-if="showReload">
        <v-btn variant="outlined" size="small" :prepend-icon="mdiRefresh" @click="emit('reload')"
          >再読み込み</v-btn
        >
      </div>
    </div>
  </DetailCard>
</template>

<style scoped>
.lock-card {
  display: grid;
  gap: 8px;
  padding: 16px;
}
.lock-card p {
  margin: 0;
}
.lock-card__headline {
  display: flex;
  gap: 8px;
  align-items: center;
  font-weight: 600;
}
.lock-card__guide {
  color: rgb(var(--v-theme-on-surface-variant));
  font-size: 0.875rem;
}
</style>
