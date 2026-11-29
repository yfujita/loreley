<script setup lang="ts">
// 値がないセルの「—」と、読み上げ用の理由(E 5.9・DS 4.4): 取得できなかった / 保存値が読めない / 値がない。
withDefaults(
  defineProps<{
    kind: 'unavailable' | 'unreadable' | 'none'
    /** `none` のときの読み上げ文言 */
    noneLabel?: string
  }>(),
  { noneLabel: 'なし' },
)
</script>

<template>
  <span class="text-on-surface-variant"
    >—<span class="sr-only">{{
      kind === 'unavailable'
        ? '取得できません'
        : kind === 'unreadable'
          ? '読み取れません'
          : noneLabel
    }}</span></span
  >
</template>
