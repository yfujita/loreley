import { defineConfig } from 'vitest/config'

import { devApiProxy, sharedAlias, sharedPlugins } from './vite.shared.ts'

// Admin View のビルドと開発サーバー、Vitest の設定(Admin と Search の両方のテストを実行する。SFE 9.1)。
// プラグイン・`@` の別名・`/api` の転送は Search(vite.search.config.ts)と共通で、vite.shared.ts にある。
export default defineConfig({
  base: '/admin/',
  plugins: sharedPlugins(),
  resolve: {
    alias: sharedAlias,
  },
  server: {
    proxy: devApiProxy,
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['tests/support/setup.ts'],
    include: ['src/**/*.test.ts', 'tests/support/**/*.test.ts'],
    // ブラウザのローカル時刻の表示を再現可能にする(DS 4.9)。プロセスの開始後に変えても効かないので、起動時の環境変数にする。
    env: { TZ: 'Asia/Tokyo' },
    // vuetify の部品(.js)を Vite の変換に通す(vite-plugin-vuetify が CSS・SASS の import を書き換えるため)。
    server: { deps: { inline: ['vuetify'] } },
    // 既定の true だと、2 回目以降の実行で `virtual:plugin-vuetify:…` を読めず全テストが落ちる。
    // vite-plugin-vuetify は、仮想モジュールの中身を resolveId の時にメモリへ置き load で返すため、
    // キャッシュ済みの変換結果では resolveId が呼ばれず、中身が空になる(Vitest 5・vite-plugin-vuetify 2.1.3 で確認)。
    fsModuleCache: false,
    // vi.stubGlobal(fetchStub など)を、テストごとに元へ戻す。後始末の漏れでテスト間に fetch の差し替えが残らないように。
    unstubGlobals: true,
  },
})
