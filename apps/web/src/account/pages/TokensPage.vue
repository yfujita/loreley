<script setup lang="ts">
// API トークン(認証の設計 11 章、画面仕様 3.3)。一覧・発行・削除。
import { computed, nextTick, onMounted, ref, shallowRef, useTemplateRef } from 'vue'

import {
  deleteToken,
  issueToken,
  listTokens,
  type ApiToken,
  type AuthApiError,
  type IssuedToken,
} from '@/account/api'
import AccountLayout from '@/account/components/AccountLayout.vue'
import FailureAlert from '@/account/components/FailureAlert.vue'
import IssuedTokenDialog from '@/account/components/IssuedTokenDialog.vue'
import TokenIssueForm from '@/account/components/TokenIssueForm.vue'
import { describeFailure, type Notice } from '@/account/lib/failureText'
import { MAX_TOKENS } from '@/account/lib/tokenRules'
import { currentPagePath, loginUrl } from '@/shared/api/authRedirect'
import { fetchCurrentUser } from '@/shared/api/currentUser'
import { leavePage } from '@/shared/lib/pageNavigation'
import ConfirmDialog from '@/shared/ui/confirm-dialog/ConfirmDialog.vue'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StateBlock from '@/shared/ui/StateBlock.vue'
import TimeText from '@/shared/ui/TimeText.vue'
import { useSnackbar } from '@/shared/ui/useSnackbar'

type TokenList = { status: 'loading' | 'error' } | { status: 'ready'; items: ApiToken[] }

const snackbar = useSnackbar()

/** 利用者が未ログインでないと確かめた(それまで、フォームと一覧を出さない) */
const isUserChecked = ref(false)
const tokenList = shallowRef<TokenList>({ status: 'loading' })
const issued = shallowRef<IssuedToken | null>(null)
const isIssuing = ref(false)
const issueFailure = ref<Notice | null>(null)
/** 発行の応答が届かず、発行できたか分からない */
const isIssueUnknown = ref(false)
/** 一覧より先に、サーバーが上限を返した(ほかの端末で発行した) */
const isLimitRejected = ref(false)
const deleting = shallowRef<ApiToken | null>(null)
const isDeleting = ref(false)
const deleteFailure = ref<Notice | null>(null)

const pageHeading = useTemplateRef<HTMLHeadingElement>('pageHeading')
const issueHeading = useTemplateRef<HTMLHeadingElement>('issueHeading')
const listHeading = useTemplateRef<HTMLHeadingElement>('listHeading')
const issueForm = useTemplateRef<InstanceType<typeof TokenIssueForm>>('issueForm')
const issueFailureElement = useTemplateRef<HTMLElement>('issueFailureElement')

const tokens = computed(() => (tokenList.value.status === 'ready' ? tokenList.value.items : []))
const isLimitReached = computed(() => isLimitRejected.value || tokens.value.length >= MAX_TOKENS)

async function load(): Promise<void> {
  // 読み直しでは、今の一覧を残したまま差し替える。
  if (tokenList.value.status !== 'ready') tokenList.value = { status: 'loading' }
  try {
    tokenList.value = { status: 'ready', items: await listTokens() }
  } catch {
    tokenList.value = { status: 'error' }
  }
}

async function retryLoad(): Promise<void> {
  // 押した「再試行」は読み込み中の表示に替わって消えるので、先に見出しへ移る。
  listHeading.value?.focus()
  await load()
}

/** 未ログインならログイン画面へ移る。それ以外は、一覧を読み始める。 */
async function openForLoggedInUser(): Promise<void> {
  try {
    const user = await fetchCurrentUser()
    if (user.isGuest) return leavePage(loginUrl(currentPagePath()))
  } catch {
    // 利用者を読めなくても画面は開く。権限は、トークンの API が自分で確かめる。
  }
  isUserChecked.value = true
  await load()
}

onMounted(() => {
  document.title = 'API トークン - Loreley'
  pageHeading.value?.focus()
  void openForLoggedInUser()
})

async function issue(name: string, expiresInDays: number): Promise<void> {
  isIssuing.value = true
  issueFailure.value = null
  isIssueUnknown.value = false
  try {
    const token = await issueToken(name, expiresInDays)
    issueForm.value?.reset()
    // ダイアログは、閉じたら開く直前の要素へフォーカスを戻す。「発行」を有効に戻して、フォーカスしてから開く。
    isIssuing.value = false
    await nextTick()
    issueForm.value?.focusIssueButton()
    issued.value = token
    void load()
  } catch (thrown) {
    const error = thrown as AuthApiError
    if (error.kind !== 'api') {
      isIssueUnknown.value = true
      void load()
    } else if (error.code === 'token_limit_reached') {
      isLimitRejected.value = true
      void load()
    } else {
      issueFailure.value = describeFailure(error)
    }
    // 送信中に無効にした「発行」からはフォーカスが外れるので、失敗を示す場所へ移る。上限のときは
    // 「発行」を押せないままなので、見出しへ移る。
    await nextTick()
    const destination = isLimitRejected.value ? issueHeading.value : issueFailureElement.value
    destination?.focus()
  } finally {
    isIssuing.value = false
  }
}

async function closeIssued(): Promise<void> {
  issued.value = null
  if (!isLimitReached.value) return
  // 上限に達して「発行」を押せないときは、ダイアログが戻せないので、見出しへ移る。
  await nextTick()
  issueHeading.value?.focus()
}

function confirmDelete(token: ApiToken): void {
  deleteFailure.value = null
  deleting.value = token
}

async function executeDelete(): Promise<void> {
  const token = deleting.value
  if (token === null || isDeleting.value) return
  isDeleting.value = true
  deleteFailure.value = null
  try {
    await deleteToken(token.token_id)
  } catch (thrown) {
    const error = thrown as AuthApiError
    // すでにないものは、削除できたのと同じ。
    if (!(error.kind === 'api' && error.code === 'token_not_found')) {
      deleteFailure.value = describeFailure(error)
      return
    }
  } finally {
    isDeleting.value = false
  }
  // 押した「削除」を先に一覧から消す(ダイアログが、消える要素へフォーカスを戻さないように)。
  tokenList.value = { status: 'ready', items: tokens.value.filter((item) => item !== token) }
  deleting.value = null
  isLimitRejected.value = false
  snackbar.show('API トークンを削除しました')
  void load()
  await nextTick()
  listHeading.value?.focus()
}
</script>

<template>
  <AccountLayout is-bar-shown>
    <div class="tokens-page">
      <h1 ref="pageHeading" class="text-page-title" tabindex="-1">API トークン</h1>
      <p class="text-on-surface-variant">
        AI エージェント(MCP クライアント)から、あなたの権限で文書を検索するための鍵です。
      </p>

      <StateBlock v-if="!isUserChecked" kind="loading" :rows="3" />

      <v-card v-if="isUserChecked" class="tokens-page__card">
        <h2 ref="issueHeading" class="text-section-title" tabindex="-1">トークンを発行</h2>
        <div v-if="issueFailure !== null || isIssueUnknown" ref="issueFailureElement" tabindex="-1">
          <FailureAlert v-if="issueFailure !== null" :notice="issueFailure" />
          <PageAlert v-else type="warning" title="発行できたか確認できません" role="alert">
            <p>一覧に増えていたら、そのトークンは使えないので削除してください。</p>
          </PageAlert>
        </div>
        <TokenIssueForm
          ref="issueForm"
          :is-sending="isIssuing"
          :is-limit-reached="isLimitReached"
          @issue="issue"
        />
      </v-card>

      <v-card v-if="isUserChecked" class="tokens-page__card">
        <div class="tokens-page__list-header">
          <h2 ref="listHeading" class="text-section-title" tabindex="-1">発行済みのトークン</h2>
          <span v-if="tokenList.status === 'ready'" class="num text-on-surface-variant">
            {{ tokens.length }} / {{ MAX_TOKENS }} 個
          </span>
        </div>
        <StateBlock v-if="tokenList.status === 'loading'" kind="loading" :rows="3" />
        <StateBlock
          v-else-if="tokenList.status === 'error'"
          kind="error"
          title="API トークンの一覧を取得できません"
          :heading-level="3"
        >
          <v-btn variant="outlined" @click="retryLoad">再試行</v-btn>
        </StateBlock>
        <StateBlock
          v-else-if="tokens.length === 0"
          kind="empty"
          title="API トークンはまだありません"
          message="MCP クライアントをつなぐときに、上のフォームから発行します。"
          :heading-level="3"
        />
        <ul v-else class="tokens-page__list" data-testid="a3-list">
          <li v-for="token in tokens" :key="token.token_id">
            <div class="tokens-page__token">
              <p class="tokens-page__name">{{ token.name }}</p>
              <p class="text-caption-sm text-on-surface-variant">
                作成 <TimeText :value="token.created_at" /> / 期限
                <TimeText :value="token.expires_at" />
              </p>
            </div>
            <v-btn variant="text" :aria-label="`削除(${token.name})`" @click="confirmDelete(token)">
              削除
            </v-btn>
          </li>
        </ul>
      </v-card>
    </div>

    <IssuedTokenDialog :issued="issued" @close="closeIssued" />

    <ConfirmDialog
      :model-value="deleting !== null"
      level="confirm"
      :title="`API トークン「${deleting?.name ?? ''}」を削除`"
      execute-label="削除"
      :pending="isDeleting"
      testid="dlg-token-delete"
      @cancel="deleting = null"
      @execute="executeDelete"
    >
      <FailureAlert v-if="deleteFailure !== null" :notice="deleteFailure" />
      <p class="tokens-page__consequence">
        このトークンを使っているクライアントは、次の要求から検索できなくなります。元には戻せません。
      </p>
    </ConfirmDialog>
  </AccountLayout>
</template>

<style scoped>
.tokens-page {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
}
.tokens-page h1,
.tokens-page h2,
.tokens-page p,
.tokens-page__consequence {
  margin: 0;
}
.tokens-page__card {
  display: grid;
  gap: 16px;
  padding: 20px;
}
.tokens-page__list-header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.tokens-page__list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.tokens-page__list li {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
}
.tokens-page__list li + li {
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.tokens-page__token {
  flex: 1;
  min-width: 0;
}
.tokens-page__name {
  font-weight: 600;
  overflow-wrap: anywhere;
}
</style>
