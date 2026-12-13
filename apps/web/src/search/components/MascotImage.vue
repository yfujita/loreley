<script setup lang="ts">
// キャラクターの画像(UI v0.2 1.4)。装飾なので名前を付けない。大きさと位置は置く側の CSS が決める。
// 画像は静的に import して、ビルドでハッシュ付きの資産にする(SFE v0.2 3.8)。
import facePoutUrl from '@/search/assets/mascot/mascot-face-pout.jpg'
import faceSmileUrl from '@/search/assets/mascot/mascot-face-smile.jpg'
import faceSurprisedUrl from '@/search/assets/mascot/mascot-face-surprised.jpg'
import faceThinkUrl from '@/search/assets/mascot/mascot-face-think.jpg'
import jumpUrl from '@/search/assets/mascot/mascot-jump.jpg'

type MascotKind = 'jump' | 'face-smile' | 'face-pout' | 'face-think' | 'face-surprised'

// `width`・`height` は画像の実寸(縦横比を読み込みの前から確保する)。
const IMAGES: Record<MascotKind, { src: string; width: number; height: number }> = {
  jump: { src: jumpUrl, width: 331, height: 380 },
  'face-smile': { src: faceSmileUrl, width: 200, height: 200 },
  'face-pout': { src: facePoutUrl, width: 200, height: 200 },
  'face-think': { src: faceThinkUrl, width: 200, height: 200 },
  'face-surprised': { src: faceSurprisedUrl, width: 200, height: 200 },
}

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
