<script setup lang="ts">
// J2「ロック状態」カード(AF-7。jobs 2.6): リース切れ(`stalled=true`)のときだけ出す。ロックを保持していること、
// 保存上のジョブの状態は「実行中」のままであることを示す(導出。ゲート C 承認済み)。解放の入口は見出しの「ロックを解放…」。
import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
</script>

<template>
  <DetailCard title="ロック状態" testid="j2-lock">
    <p class="lock-card__text">
      ロックを保持しています。保存上のジョブの状態は「実行中」のままです。
    </p>
  </DetailCard>
</template>

<style scoped>
.lock-card__text {
  margin: 0;
  padding: 12px 16px;
}
</style>
