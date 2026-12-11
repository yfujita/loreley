// Search View のビルドと開発サーバー(SFE 3.2)。Admin(vite.config.ts)とは別のビルドで、共通部分は vite.shared.ts。
// Vitest の設定(`test`)は持たない。Vitest は vite.config.ts の 1 つで Admin と Search の両方を実行する(SFE 9.1)。
import { defineConfig } from 'vite'

import { devApiProxy, fromWebDir, sharedAlias, sharedPlugins } from './vite.shared.ts'

export default defineConfig({
  // 開発サーバーは未知のパスを `root` 直下の index.html に書き換える。`apps/web` のままだと `/search/…` に
  // Admin の index.html が返るので、Search の HTML の置き場を `root` にする。相対パスは作業ディレクトリ基準になるので絶対パス。
  root: fromWebDir('./src/search'),
  base: '/search/',
  // 既定(`node_modules/.vite`)を Admin と共有すると、事前バンドルのハッシュに `root` が入るため、
  // 2 つの開発サーバーが互いのキャッシュを作り直す。
  cacheDir: fromWebDir('./node_modules/.vite-search'),
  plugins: sharedPlugins(),
  resolve: { alias: sharedAlias },
  server: {
    // Admin の開発サーバー(5173)と同時に起動できるように。
    port: 5174,
    strictPort: true,
    proxy: devApiProxy,
  },
  build: {
    // `outDir` は `root` 基準なので絶対パス。Admin の `dist/` と分ける(`dist/search/` だと Admin のビルドが空にする)。
    outDir: fromWebDir('./dist-search'),
    // `outDir` が `root` の外のときの既定は false(警告が出る)。
    emptyOutDir: true,
  },
})
