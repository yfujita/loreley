<script setup lang="ts">
// 「範囲の決まり方と例」(開閉式。sources v0.4 2.3.1)。幅 600px 未満は、表の 1 行を縦に積む(横スクロールにすると範囲の列が読めない)。
import { SCOPE_HELP } from '@/admin/features/sources/form/connectors/webHelp'
</script>

<template>
  <details class="source-form__syntax web-scope-help" data-testid="source-form-web-scope-help">
    <summary>範囲の決まり方と例</summary>
    <div class="web-scope-help__body text-caption-sm">
      <p>{{ SCOPE_HELP.rule }}</p>
      <table class="web-scope-help__table">
        <caption>
          起点の URL と、自動で決まる範囲の例
        </caption>
        <thead>
          <tr>
            <th scope="col">起点の URL</th>
            <th scope="col">範囲の先頭部分</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="example in SCOPE_HELP.examples" :key="example.startUrl">
            <th scope="row" class="text-id">{{ example.startUrl }}</th>
            <td>
              <span class="web-scope-help__arrow" aria-hidden="true">範囲 → </span
              ><span class="text-id">{{ example.prefix }}</span>
              <span v-if="example.note !== null" class="web-scope-help__note">{{
                example.note
              }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <p>
        <strong>{{ SCOPE_HELP.warning }}</strong>{{ SCOPE_HELP.workaround }}
      </p>
      <p>
        {{ SCOPE_HELP.replacement }}<strong>{{ SCOPE_HELP.startUrlInScope }}</strong>
      </p>
    </div>
  </details>
</template>

<style scoped>
.web-scope-help__body {
  display: grid;
  gap: 8px;
  padding-top: 4px;
}
.web-scope-help__body p {
  margin: 0;
}
.web-scope-help__table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}
.web-scope-help__table caption {
  text-align: left;
  font-weight: 600;
  color: rgb(var(--v-theme-on-surface-variant));
}
.web-scope-help__table th,
.web-scope-help__table td {
  padding: 4px 8px 4px 0;
  text-align: left;
  vertical-align: top;
  overflow-wrap: anywhere;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.web-scope-help__table tbody th {
  font-weight: 400;
}
.web-scope-help__arrow {
  display: none;
}
.web-scope-help__note {
  display: block;
  color: rgb(var(--v-theme-on-surface-variant));
}
@media (max-width: 599px) {
  .web-scope-help__table,
  .web-scope-help__table caption,
  .web-scope-help__table tbody,
  .web-scope-help__table tr,
  .web-scope-help__table tbody th,
  .web-scope-help__table td {
    display: block;
  }
  .web-scope-help__table thead {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .web-scope-help__table tbody th {
    padding-bottom: 0;
    border-bottom: 0;
  }
  .web-scope-help__arrow {
    display: inline;
  }
}
</style>
