// `/account/`(ログイン・パスワード変更・API トークン)のビルドと開発サーバー。ほかのアプリとは別のビルドで、
// 共通部分は vite.shared.ts。Vitest の設定(`test`)は持たない(vite.config.ts の 1 つで全部のアプリを実行する)。
import { defineConfig } from 'vite'

import { devApiProxy, fromWebDir, sharedAlias, sharedPlugins } from './vite.shared.ts'

export default defineConfig({
  // `root`・`cacheDir`・`outDir` の指定の理由は vite.search.config.ts と同じ。
  root: fromWebDir('./src/account'),
  base: '/account/',
  cacheDir: fromWebDir('./node_modules/.vite-account'),
  plugins: sharedPlugins(),
  resolve: { alias: sharedAlias },
  server: {
    port: 5176,
    strictPort: true,
    proxy: devApiProxy,
  },
  build: {
    outDir: fromWebDir('./dist-account'),
    emptyOutDir: true,
  },
})
