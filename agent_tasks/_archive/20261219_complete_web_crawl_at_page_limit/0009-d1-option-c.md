# 0009 D1: 案 C への書き直しと確認

- 日付: 2026-12-19
- 担当: system-designer、document-reviewer

## 実施したこと

- system-designer が設計書を案 C に書き直した。保持の上限と、robots の事前判定はない。上限の判定は「処理済みの URL を飛ばした後、robots の判定の前」に置く。
- document-reviewer が確認した。残る Critical / Important はない。任意の指摘 1 件(13.1 の「ちょうど `max_pages`」の条件)は反映した。
- C にした結果、新しいユーザー判断は出ていない。
- 設計書・UI 仕様・プロダクト設計をコミットした。
- I2(Admin View)は、C の影響を受けないので、確認と並行して始めた。

## 次にやること

- I1(Crawler)、I2 の完了待ち → I3(結合テスト)
