"""E2E の blob を結合した結果(JSON)から、件数を集計し、シャードの欠損を検知する。

e2e-report ジョブが使う。

入力(環境変数):
- E2E_BLOB_DIR: ダウンロードした blob(`report-<n>.zip`)の置き場所
- E2E_REPORT_JSON: `playwright merge-reports --reporter=json` の出力ファイル
- E2E_EXPECTED_SHARDS: シャードの数(ワークフローの matrix と一致させる)
出力:
- GITHUB_OUTPUT: flaky_count、unexpected_count、blob_count、upload_html(true / false)
  JSON を読めなかったときは、flaky_count と unexpected_count を書かない(ci_result.py は表示を省く)。
- Step Summary(GITHUB_STEP_SUMMARY。未設定なら標準出力)
終了コード: 0=成功、1=blob が足りない、JSON を読めない、または実行されたテストが 0 件。

テストの失敗(unexpected)だけでは失敗にしない。失敗は e2e ジョブの結果が ci-result に伝える。
ここで失敗にするのは、集計の元になる blob や結合結果が欠けて、件数を信頼できないとき、
または実行されたテストが 0 件のとき。
"""

import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Stats:
    expected: int
    skipped: int
    unexpected: int
    flaky: int


@dataclass
class Report:
    expected_shards: int
    blob_count: int
    stats: Stats | None
    problems: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.problems

    @property
    def needs_html_report(self) -> bool:
        """失敗・flaky・欠損のどれかがあるとき、原因を調べるための HTML(Trace を含む)を保存する。"""
        if self.stats is None:
            return True
        return self.stats.unexpected > 0 or self.stats.flaky > 0 or not self.passed


class InvalidReport(Exception):
    """結合結果の JSON を読めない、または想定外の形。"""


def count_blobs(blob_dir: Path) -> int:
    if not blob_dir.is_dir():
        return 0
    return len(list(blob_dir.glob("*.zip")))


def _read_count(stats: object, key: str) -> int:
    value = stats.get(key) if isinstance(stats, dict) else None
    # bool は int のサブクラスなので、数値として扱わない。
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise InvalidReport(f"stats.{key} が 0 以上の整数ではない: {value!r}")
    return value


def read_stats(report_json: Path) -> Stats:
    try:
        parsed = json.loads(report_json.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise InvalidReport(f"{report_json} を読めない: {error}") from error
    stats = parsed.get("stats") if isinstance(parsed, dict) else None
    if not isinstance(stats, dict):
        raise InvalidReport("JSON に stats がない")
    return Stats(
        expected=_read_count(stats, "expected"),
        skipped=_read_count(stats, "skipped"),
        unexpected=_read_count(stats, "unexpected"),
        flaky=_read_count(stats, "flaky"),
    )


def build_report(blob_dir: Path, report_json: Path, expected_shards: int) -> Report:
    blob_count = count_blobs(blob_dir)
    report = Report(expected_shards=expected_shards, blob_count=blob_count, stats=None)
    if blob_count < expected_shards:
        # シャードが欠けると、件数が少ないまま成功に見えてしまう。
        # 取得できた分は結合して残すが、失敗にする。
        report.problems.append(
            f"blob が {blob_count} 個しかない(シャードは {expected_shards} 個)。"
            "欠けたシャードの結果を集計できていない"
        )
    try:
        report.stats = read_stats(report_json)
    except InvalidReport as error:
        report.problems.append(f"結合結果を読めない: {error}")
        return report
    stats = report.stats
    if stats.expected + stats.unexpected + stats.flaky == 0:
        # blob が揃っていても、テストが 1 件も実行されていなければ、何も確かめていない。
        # (skipped は実行されていないので数えない)
        report.problems.append("実行されたテストが 0 件(何も確かめていない)")
    return report


def render_summary(report: Report) -> str:
    lines = [f"## E2E のレポート: {'成功' if report.passed else '失敗'}", ""]
    lines.append(f"- blob: {report.blob_count} / {report.expected_shards} シャード")
    if report.stats is not None:
        stats = report.stats
        lines.extend(
            [
                f"- 成功(期待どおり): {stats.expected}",
                f"- 失敗(unexpected): {stats.unexpected}",
                f"- flaky(リトライで成功): {stats.flaky}",
                f"- skipped: {stats.skipped}",
                f"- 合計: {stats.expected + stats.unexpected + stats.flaky + stats.skipped}",
            ]
        )
    lines.append("")
    if report.problems:
        lines.append("### 問題")
        lines.extend(f"- {problem}" for problem in report.problems)
        lines.append("")
    if report.needs_html_report:
        lines.append("HTML レポート(Trace を含む)を成果物 `playwright-report` に保存した。")
        lines.append("")
    return "\n".join(lines)


def render_outputs(report: Report) -> str:
    lines = [
        f"blob_count={report.blob_count}",
        f"upload_html={'true' if report.needs_html_report else 'false'}",
    ]
    if report.stats is not None:
        lines.extend(
            [f"flaky_count={report.stats.flaky}", f"unexpected_count={report.stats.unexpected}"]
        )
    return "\n".join(lines) + "\n"


def _read_expected_shards(env: Mapping[str, str]) -> int:
    raw = env.get("E2E_EXPECTED_SHARDS", "")
    if not raw.isdecimal() or int(raw) == 0:
        raise ValueError(f"E2E_EXPECTED_SHARDS は 1 以上の整数で指定する: {raw!r}")
    return int(raw)


def main(env: Mapping[str, str]) -> int:
    try:
        expected_shards = _read_expected_shards(env)
    except ValueError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1

    report = build_report(
        blob_dir=Path(env.get("E2E_BLOB_DIR", "all-blob-reports")),
        report_json=Path(env.get("E2E_REPORT_JSON", "merged-report/results.json")),
        expected_shards=expected_shards,
    )

    output_path = env.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output_file:
            output_file.write(render_outputs(report))

    summary = render_summary(report)
    summary_path = env.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary_file:
            summary_file.write(summary + "\n")
    else:
        print(summary)

    for problem in report.problems:
        print(f"::error::{problem}", file=sys.stderr)
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main(os.environ))
