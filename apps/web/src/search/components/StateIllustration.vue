<script setup lang="ts">
// 状態ブロックのイラスト(顔の画像+意味のアイコンのバッジ。UI v0.2 5.8)。`StateBlock` の `illustration` に入れる。
import MascotImage from '@/search/components/MascotImage.vue'

defineProps<{
  face: 'face-smile' | 'face-pout' | 'face-think' | 'face-surprised'
  /** バッジのアイコン(SVG パス) */
  icon: string
  tone: 'neutral' | 'error'
}>()
</script>

<template>
  <div class="state-illustration" :class="`state-illustration--${tone}`">
    <MascotImage :kind="face" class="state-illustration__face" />
    <span class="state-illustration__badge">
      <v-icon :icon="icon" size="20" />
    </span>
  </div>
</template>

<style scoped>
.state-illustration {
  position: relative;
  width: var(--q-face-size, 96px);
  height: var(--q-face-size, 96px);
}
.state-illustration__face {
  display: block;
  width: 100%;
  height: 100%;
}
.state-illustration__badge {
  position: absolute;
  right: -6px;
  bottom: 2px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: rgb(var(--v-theme-surface-variant));
  color: rgb(var(--v-theme-on-surface-variant));
  box-shadow: 0 0 0 3px rgb(var(--v-theme-surface));
}
.state-illustration--error .state-illustration__badge {
  background: rgb(var(--v-theme-error-container));
  color: rgb(var(--v-theme-error));
}
</style>
