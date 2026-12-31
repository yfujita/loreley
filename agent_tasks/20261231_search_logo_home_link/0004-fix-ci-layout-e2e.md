# CI の E2E の失敗への対応

## 失敗

PR #182 の `e2e (shard 4)`。`search/layout.spec.ts` の 668px で、ロゴとキャラクターの間が 30px(40px 以上が必要)。

## 原因

テストは字幅の差を避けるため `.app-logo` の幅を固定し、「Loreley」の親要素を測っていた。`AppLogo` に内側の要素を足したため、親が幅の固定されない内側の要素に変わった。画面の配置は変えていない。

## 対応

`layout.spec.ts` と `searchForm.spec.ts` で、測る対象を `.app-logo` にした(変更前と同じ要素)。

## 検証

- 字幅の広いフォント(Verdana と字間)に差し替えて 600・667・668px を実行: 修正前は 3 件失敗、修正後は 3 件成功(差し替えは確認後に戻した)。
- format・lint・typecheck、`search/layout.spec.ts`・`search/searchForm.spec.ts` が成功。
