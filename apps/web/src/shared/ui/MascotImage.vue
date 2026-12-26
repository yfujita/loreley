<script lang="ts">
// 画像は静的に import して、ビルドでハッシュ付きの資産にする(SFE v0.2 3.8)。
import faceChatThinkUrl from '@/shared/assets/mascot/mascot-face-chat-think.jpg'
import facePoutUrl from '@/shared/assets/mascot/mascot-face-pout.jpg'
import faceSmileUrl from '@/shared/assets/mascot/mascot-face-smile.jpg'
import faceSurprisedUrl from '@/shared/assets/mascot/mascot-face-surprised.jpg'
import faceThinkUrl from '@/shared/assets/mascot/mascot-face-think.jpg'
import jumpUrl from '@/shared/assets/mascot/mascot-jump.jpg'

type MascotKind =
  'jump' | 'face-smile' | 'face-pout' | 'face-think' | 'face-surprised' | 'face-chat-think'

// `width`・`height` は画像の実寸(縦横比を読み込みの前から確保する)。
const IMAGES: Record<MascotKind, { src: string; width: number; height: number }> = {
  jump: { src: jumpUrl, width: 331, height: 380 },
  'face-smile': { src: faceSmileUrl, width: 200, height: 200 },
  'face-pout': { src: facePoutUrl, width: 200, height: 200 },
  'face-think': { src: faceThinkUrl, width: 200, height: 200 },
  'face-surprised': { src: faceSurprisedUrl, width: 200, height: 200 },
  'face-chat-think': { src: faceChatThinkUrl, width: 400, height: 400 },
}

/** 後で切り替える画像を読み込んでおく。最初の切り替えで空白が出ないようにするため。 */
export function preloadMascots(kinds: readonly MascotKind[]): void {
  for (const kind of kinds) {
    new Image().src = IMAGES[kind].src
  }
}
</script>

<script setup lang="ts">
// キャラクターの画像(UI v0.2 1.4)。装飾なので名前を付けない。大きさと位置は置く側の CSS が決める。
defineProps<{ kind: MascotKind }>()
</script>

<template>
  <img
    class="mascot-image"
    :src="IMAGES[kind].src"
    :width="IMAGES[kind].width"
    :height="IMAGES[kind].height"
    alt=""
  />
</template>

<style scoped>
.mascot-image {
  pointer-events: none;
  user-select: none;
}
</style>
