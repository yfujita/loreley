<script setup lang="ts">
// 利用者メニュー(認証の画面仕様 4 章)。全 View と `/account/` の通常の画面に置く。
// 利用者(`me`)を読めない間・読めないときは、アイコンだけにし、管理画面の導線を出さない。
// Search と Chat は未ログインの人も使うので、利用者が分からない間は状態の表示とログアウトだけにする。
import {
  computed,
  nextTick,
  onMounted,
  ref,
  shallowRef,
  useId,
  useTemplateRef,
  watch,
  type ComponentPublicInstance,
} from 'vue'

import { currentPagePath, loginUrl, passwordUrl } from '@/shared/api/authRedirect'
import {
  fetchCurrentUser,
  logout,
  PAGE_AFTER_LOGOUT,
  type CurrentUser,
} from '@/shared/api/currentUser'
import { leavePage } from '@/shared/lib/pageNavigation'
import { mdiAccountCircleOutline, mdiChevronDown, mdiOpenInNew } from '@/shared/theme/icons'
import PageAlert from '@/shared/ui/PageAlert.vue'

const props = withDefaults(
  defineProps<{
    /** どの画面に置くか。行き先の項目が変わる */
    app: 'search' | 'chat' | 'admin' | 'account'
    /**
     * `responsive`: 幅 600px 以上は名前つき、未満はアイコンだけ。`icon`: 常にアイコンだけ。
     * `block`: 幅いっぱいの名前つき(サイドバー)
     */
    form?: 'responsive' | 'icon' | 'block'
    /** リンクを別のタブで開く(同じタブで移ると消える内容があるとき) */
    opensInNewTab?: boolean
  }>(),
  { form: 'responsive', opensInNewTab: false },
)

type Account = { status: 'loading' | 'failed' } | { status: 'ready'; user: CurrentUser }

const account = shallowRef<Account>({ status: 'loading' })
const isOpen = ref(false)
const isRetrying = ref(false)
const isLoggingOut = ref(false)
const hasLogoutFailed = ref(false)
const pagePathAtOpen = ref('')
const card = useTemplateRef<ComponentPublicInstance>('card')
const list = useTemplateRef<ComponentPublicInstance>('list')
const logoutItem = useTemplateRef<ComponentPublicInstance>('logoutItem')
const descriptionId = useId()

// 「再試行」で読み直す間は、失敗の表示を残す。読み込み中の表示に戻すと「再試行」が消え、フォーカスが
// 「ログアウト」に移ってしまう。
async function loadUser(): Promise<void> {
  try {
    account.value = { status: 'ready', user: await fetchCurrentUser() }
  } catch {
    // 読めなくても、ログアウトは使える。
    account.value = { status: 'failed' }
  }
}

// 無効にするとフォーカスが外れるので、項目は `aria-disabled` にして、重ねて押しても送らないことはここで守る。
async function retryLoadUser(): Promise<void> {
  if (isRetrying.value) return
  isRetrying.value = true
  await loadUser()
  isRetrying.value = false
}

onMounted(loadUser)

const user = computed(() => (account.value.status === 'ready' ? account.value.user : null))
const isGuest = computed(() => user.value?.isGuest === true)
/** 利用者が分からないことを示す状態(Search・Chat だけ)。ほかは null */
const unknownStatus = computed(() => {
  const isOpenToGuest = props.app === 'search' || props.app === 'chat'
  return isOpenToGuest && account.value.status !== 'ready' ? account.value.status : null
})
const hasDescription = computed(() => isGuest.value || unknownStatus.value !== null)

const displayName = computed(() => {
  if (user.value === null) return null
  return user.value.isGuest ? '未ログイン' : user.value.username
})
const buttonLabel = computed(() =>
  displayName.value === null ? 'アカウントメニュー' : `アカウントメニュー(${displayName.value})`,
)

type MenuLink = { label: string; href: string }

const links = computed<MenuLink[]>(() => {
  if (unknownStatus.value !== null) return []
  if (isGuest.value) return [{ label: 'ログイン', href: loginUrl(pagePathAtOpen.value) }]

  const isAdminLinkShown = user.value?.role === 'admin' && props.app !== 'admin'
  // パスワード変更の画面からは、`next` を入れ子にしない。
  const isPasswordPage = pagePathAtOpen.value.startsWith('/account/password')
  return [
    ...(isAdminLinkShown ? [{ label: '管理画面', href: '/admin/' }] : []),
    ...(props.app === 'admin' ? [{ label: '検索画面', href: '/search/' }] : []),
    { label: 'API トークン', href: '/account/tokens' },
    {
      label: 'パスワードを変更',
      href: isPasswordPage ? pagePathAtOpen.value : passwordUrl(pagePathAtOpen.value),
    },
  ]
})
// guest の「ログイン」は同じタブで開く。ログインすると元のタブの会話も破棄されるので、別のタブにしても残せない。
const isLinkOpenedInNewTab = computed(() => props.opensInNewTab && !isGuest.value)

function onToggle(open: boolean): void {
  if (!open) return
  // SPA の中の移動で URL が変わるので、開くたびに読む。
  pagePathAtOpen.value = currentPagePath()
  hasLogoutFailed.value = false
}

function focusFirstItem(): void {
  const element = list.value?.$el as HTMLElement | undefined
  element?.querySelector<HTMLElement>('[role="menuitem"]')?.focus()
}

function isFocusInMenu(): boolean {
  const element = card.value?.$el as HTMLElement | undefined
  return element?.contains(document.activeElement) === true
}

// 開いている間に結果が届くと項目が入れ替わる。フォーカスのあった項目が消えたら、最初の項目に移す。
watch(account, async () => {
  const hadFocus = isFocusInMenu()
  await nextTick()
  if (hadFocus && !isFocusInMenu()) focusFirstItem()
})

async function logOut(): Promise<void> {
  if (isLoggingOut.value) return
  isLoggingOut.value = true
  hasLogoutFailed.value = false
  try {
    await logout()
  } catch {
    hasLogoutFailed.value = true
    isLoggingOut.value = false
    // 無効にした項目からはフォーカスが外れるので、押し直せるように戻す。
    await nextTick()
    ;(logoutItem.value?.$el as HTMLElement | undefined)?.focus()
    return
  }
  leavePage(PAGE_AFTER_LOGOUT)
}
</script>

<template>
  <!-- `close-on-back` は、開いている間だけにする。常に有効だと、閉じていても Router の移動を 1 タスク遅らせる。 -->
  <v-menu
    v-model="isOpen"
    :close-on-back="isOpen"
    :close-on-content-click="false"
    :location="form === 'block' ? 'top start' : 'bottom end'"
    @update:model-value="onToggle"
    @after-enter="focusFirstItem"
  >
    <template #activator="{ props: activator }">
      <v-btn
        v-bind="activator"
        variant="text"
        color="on-surface"
        class="user-menu__button"
        :class="`user-menu__button--${form}`"
        :aria-label="buttonLabel"
        data-testid="user-menu"
      >
        <v-icon :icon="mdiAccountCircleOutline" size="20" />
        <template v-if="displayName !== null && form !== 'icon'">
          <span class="user-menu__name">{{ displayName }}</span>
          <v-icon class="user-menu__chevron" :icon="mdiChevronDown" size="18" />
        </template>
      </v-btn>
    </template>
    <v-card ref="card" class="user-menu" width="240" data-testid="user-menu-content">
      <PageAlert v-if="hasLogoutFailed" class="user-menu__alert" type="error" role="alert">
        ログアウトできませんでした。しばらくしてから、もう一度お試しください。
      </PageAlert>
      <div v-if="hasDescription" :id="descriptionId" class="user-menu__description">
        <p v-if="unknownStatus !== null" class="user-menu__note" role="status">
          {{
            unknownStatus === 'loading' || isRetrying
              ? 'ログイン状態を確認しています'
              : 'ログイン状態を確認できません'
          }}
        </p>
        <template v-else>
          <p class="user-menu__user">未ログイン</p>
          <p class="user-menu__note">公開されている範囲の文書を検索できます。</p>
          <p v-if="opensInNewTab" class="user-menu__note">
            ログイン画面に移ると、この会話は消えます。
          </p>
        </template>
      </div>
      <p v-else-if="user !== null" class="user-menu__user">{{ user.username }}</p>
      <v-list
        ref="list"
        role="menu"
        aria-label="アカウントメニュー"
        :aria-describedby="hasDescription ? descriptionId : undefined"
      >
        <v-list-item
          v-for="link in links"
          :key="link.label"
          role="menuitem"
          :href="link.href"
          :target="isLinkOpenedInNewTab ? '_blank' : undefined"
          :rel="isLinkOpenedInNewTab ? 'noopener' : undefined"
          :data-testid="isGuest ? 'user-menu-login' : undefined"
          @click="isOpen = false"
        >
          <v-list-item-title class="user-menu__item">
            {{ link.label }}
            <template v-if="isLinkOpenedInNewTab">
              <v-icon :icon="mdiOpenInNew" size="14" />
              <span class="sr-only">(別タブで開く)</span>
            </template>
          </v-list-item-title>
        </v-list-item>
        <v-list-item
          v-if="unknownStatus === 'failed'"
          role="menuitem"
          data-testid="user-menu-retry"
          :aria-disabled="isRetrying ? 'true' : undefined"
          @click="retryLoadUser"
        >
          <v-list-item-title>{{ isRetrying ? '再試行中…' : '再試行' }}</v-list-item-title>
        </v-list-item>
        <template v-if="!isGuest">
          <v-divider
            v-if="links.length > 0 || unknownStatus === 'failed'"
            class="user-menu__divider"
          />
          <v-list-item ref="logoutItem" role="menuitem" :disabled="isLoggingOut" @click="logOut">
            <v-list-item-title>{{
              isLoggingOut ? 'ログアウト中…' : 'ログアウト'
            }}</v-list-item-title>
          </v-list-item>
        </template>
      </v-list>
    </v-card>
  </v-menu>
</template>

<style scoped>
.user-menu__button {
  min-width: 36px;
  padding-inline: 8px;
}
.user-menu__button :deep(.v-btn__content) {
  gap: 6px;
}
.user-menu__name {
  min-width: 0;
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
}
/* 上部バーに入りきらないときは、名前を縮めて省略する(Chat の会話の画面は、ほかのボタンが多い)。 */
.user-menu__button--responsive {
  flex-shrink: 1;
}
.user-menu__button--responsive :deep(.v-btn__content) {
  min-width: 0;
}
.user-menu__button--block {
  justify-content: flex-start;
  width: 100%;
  min-height: 40px;
  padding-inline: 12px;
}
.user-menu__button--block :deep(.v-btn__content) {
  justify-content: flex-start;
  width: 100%;
  min-width: 0;
  gap: 12px;
}
.user-menu__button--block .user-menu__name {
  min-width: 0;
}
.user-menu__button--block .user-menu__chevron {
  margin-left: auto;
}
.user-menu__button--icon {
  width: 36px;
  padding-inline: 0;
}
@media (max-width: 599px) {
  .user-menu__button--icon,
  .user-menu__button--responsive {
    width: 44px;
    min-width: 44px;
    height: 44px;
    padding-inline: 0;
  }
  .user-menu__button--responsive .user-menu__name,
  .user-menu__button--responsive .user-menu__chevron {
    display: none;
  }
}
/* メニューは `.v-application` の外に描かれ、本文の文字の大きさ(14px)を継がない。 */
.user-menu {
  font-size: 0.875rem;
  line-height: 1.5714;
  box-shadow: var(--q-shadow-menu, 0 4px 12px rgba(26, 37, 48, 0.16));
  border-radius: 4px;
}
.user-menu__alert {
  margin: 8px;
}
.user-menu__user {
  margin: 0;
  padding: 12px 16px 4px;
  font-weight: 600;
  overflow-wrap: anywhere;
}
.user-menu__note {
  margin: 0;
  padding: 0 16px;
  font-size: 0.75rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
.user-menu__note:first-child {
  padding-top: 12px;
}
.user-menu__item {
  display: flex;
  align-items: center;
  gap: 6px;
}
.user-menu__divider {
  margin-block: 4px;
}
</style>
