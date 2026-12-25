// Chat View のビルドと開発サーバー(CFE 1 章)。Admin・Search とは別のビルドで、共通部分は vite.shared.ts。
// Vitest の設定(`test`)は持たない。Vitest は vite.config.ts の 1 つで全部のアプリを実行する。
import { defineConfig } from 'vite'

import { devApiProxy, fromWebDir, sharedAlias, sharedPlugins } from './vite.shared.ts'

export default defineConfig({
  // `root`・`cacheDir`・`outDir` の指定の理由は vite.search.config.ts と同じ。
  root: fromWebDir('./src/chat'),
  base: '/chat/',
  cacheDir: fromWebDir('./node_modules/.vite-chat'),
  plugins: sharedPlugins(),
  resolve: { alias: sharedAlias },
  server: {
    port: 5175,
    strictPort: true,
    proxy: devApiProxy,
  },
  build: {
    outDir: fromWebDir('./dist-chat'),
    emptyOutDir: true,
  },
})
