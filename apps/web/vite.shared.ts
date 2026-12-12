// Admin(vite.config.ts)と Search(vite.search.config.ts)の Vite 設定の共通部分(SFE 3.2)。
// 設定の二重管理を避けるため、プラグイン・`@` の別名・開発サーバーの `/api` の転送をここに 1 か所で持つ。
//
// パスは**このファイルからの絶対パス**で持つ。Vite は相対パスを各設定の `root` 基準で解決し、
// Search の `root` は `src/search` なので、相対パスのままだと `src/search/src/shared/...` を指して壊れる(SFE 3.2)。
import { fileURLToPath, URL } from 'node:url'

import vue from '@vitejs/plugin-vue'
import type { AliasOptions, PluginOption, ProxyOptions } from 'vite'
import vuetify from 'vite-plugin-vuetify'

/** `apps/web` からの相対パスを、実行場所によらない絶対パスにする。 */
export function fromWebDir(relativePath: string): string {
  return fileURLToPath(new URL(relativePath, import.meta.url))
}

// 既定の転送先は compose の web コンテナの公開ポート(WEB_HOST_PORT の既定値)。
// 使う前に compose で web を起動しておく。api はホストに公開されないので、WEB_HOST_PORT を変えたときなどは
// LORELEY_DEV_API_TARGET で上書きする。
// VITE_ を付けないのは、クライアントのコードに露出させない dev 専用の値だから。
const devApiTarget = process.env.LORELEY_DEV_API_TARGET || 'http://127.0.0.1:8090'

/** プラグイン。インスタンスを設定ごとに作るため関数にする。 */
export function sharedPlugins(): PluginOption[] {
  return [
    vue(),
    vuetify({
      autoImport: true,
      styles: { configFile: fromWebDir('./src/shared/theme/settings.scss') },
    }),
  ]
}

export const sharedAlias: AliasOptions = {
  '@': fromWebDir('./src'),
}

/** 開発サーバーの `server.proxy`。 */
export const devApiProxy: Record<string, ProxyOptions> = {
  '/api': { target: devApiTarget },
}
