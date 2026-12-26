# 要件確認

## 実施した作業
requirements-clarifier で要件定義と現状の実装・設計書を突き合わせた。結果は REQUIREMENTS_READY(ユーザーへの質問なし)。

## 確定した解釈(前提。プラン承認時にユーザーへ示す)
- A1: 列挙のエラーで列挙全体が失敗する動作は変えない。失敗の原因の対象と理由を WARN で出し、「スキップ」ではなく「列挙の失敗」と分かる文言にする。列挙で飛ばして続けるのは Web の「その他の 4xx」だけで、既に WARN を出している。
- A2: 取得段階の fetch_not_found は WARN にする(スキップ記録され、ジョブが partially_succeeded になるため)。列挙中の 404・410、robots、noindex、範囲外は WARN にしない。
- A3: 原本サイズ超過は設計上スキップではないが登録されないので、別の文言で WARN を出す。
- A4: クエリだけが違う URL は同じ表示になり、表示は 200 文字で切れる。伏せる制約は守り、必要なら document_id などの併記を設計で検討する。
- 登録段階のスキップ(document_rejected)は対象外。
- ログ量は対象数に比例して増える。抑制設定は追加せず README に書く。
- 生の例外メッセージを出さない(本タスクの要件を優先)。

## 設計時に決めること
1. Web の出力位置(推奨: Transport._request_once の pacer.wait の後)。リトライのログとの役割分担。
2. job_id・source_id・段階の渡し方(connectors はジョブを知らない依存ルール R5 を守る)。
3. WARN は Connector か crawl のどちらか一方で、確定時に 1 回だけ出す。
4. FS のルートは固定表記。ルートのエラー説明文は root の絶対パスを含むので WARN にそのまま使わない。
5. ログの文言・言語(既存は Web が日本語、FS と crawl が英語)。
6. 更新する設計書: FS 9.4(と 4.4)、Web 12.5、module-structure R11。README は apps/crawler/README.md。

## 現状の主な事実(apps/crawler/src/loreley_crawler/ から)
- Web の通信はすべて connectors/web/transport.py:293-311 を通る。キャッシュヒットは connectors/web/fetch.py:47-50。
- 取得のスキップは crawl/outcomes.py:47-70 で記録されるがログに出ない。列挙失敗のログは crawl/executor.py:196-210。
- tests/connectors/filesystem/test_enumeration.py:619-657 は途中ログがないことを確認しているので変更が必要。

## 変更したファイル
STATUS.md と本ファイルのみ。

## 次にやること
planner で作業プランを作成し、ユーザーの承認を得る。
