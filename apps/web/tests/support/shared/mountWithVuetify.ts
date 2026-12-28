// Vitest 用: `shared/ui` の部品を、アプリの組み立て(`<app>/app/setupVuetify.ts`)に依存せずにマウントする。
import { mount } from '@vue/test-utils'
import type { Component } from 'vue'
import { createVuetify } from 'vuetify'

import { vuetifyDefaults } from '@/shared/theme/defaults'
import { iconOptions } from '@/shared/theme/icons'

/**
 * VMenu などは body に描くので `attachTo: document.body`。`transition` の既定のスタブは外す
 * (スタブだと `after-enter`・`after-leave` が起きず、メニューのフォーカスの移動を確かめられない)。
 */
export function mountWithVuetify(component: Component, props: Record<string, unknown>) {
  return mount(component, {
    props,
    attachTo: document.body,
    global: {
      plugins: [createVuetify({ defaults: vuetifyDefaults, icons: iconOptions })],
      stubs: { transition: false },
    },
  })
}
