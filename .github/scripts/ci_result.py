"""各ジョブの結果を集約し、品質ゲート(ci-result ジョブ)の成否を決める。

入力(環境変数): NEEDS_JSON(ワークフローの `toJSON(needs)`)。`changes` ジョブの出力も、
needs の中の `changes.outputs` から読む。
出力: Step Summary(GITHUB_STEP_SUMMARY。未設定なら標準出力)に Markdown を書く。
終了コード: 0=成功、1=失敗。

判定:
- `changes` が success でなければ失敗。
- いずれかのジョブが failure / cancelled なら失敗。
- 必要なジョブが success 以外(skipped を含む)なら失敗。不要で skipped なら成功。
- 入力が不正(JSON が壊れている、ジョブがない、フラグがない、想定外の値)なら失敗。
  成功を確認できないものは、成功扱いにしない。

ci-result ジョブの `needs` には EXPECTED_JOBS をすべて入れること。
"""

import json
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field

# ci-result の needs に入れるジョブ。ワークフローの `needs` と一致させる。
EXPECTED_JOBS = (
    "changes",
    "ci-scripts",
    "python",
    "web",
    "openapi",
    "e2e",
    "e2e-report",
    "it",
    "admin-real-backend",
)

COMPONENTS = frozenset({"indexer", "crawler", "api", "mcp", "chat"})
KNOWN_RESULTS = frozenset({"success", "failure", "cancelled", "skipped"})

# e2e-report ジョブの出力のうち、flaky の件数を入れる名前。出力がなければ表示を省く。
FLAKY_OUTPUT_NAME = "flaky_count"


@dataclass(frozen=True)
class JobRow:
    name: str
    result: str
    required: bool | None  # None は、必要かどうかを判定できなかったとき


@dataclass
class Verdict:
    problems: list[str] = field(default_factory=list)
    rows: list[JobRow] = field(default_factory=list)
    changes_reason: str | None = None
    flaky_count: str | None = None

    @property
    def passed(self) -> bool:
        return not self.problems


class InvalidInput(Exception):
    """入力の形が想定と違う。判定は失敗にする。"""


def _parse_json(raw: str | None, label: str) -> object:
    if raw is None or raw.strip() == "":
        raise InvalidInput(f"{label} が空")
    try:
        return json.loads(raw)
    except ValueError as error:
        raise InvalidInput(f"{label} が JSON として不正: {error}") from error


def read_results(needs: object) -> dict[str, Mapping[str, object]]:
    """needs の JSON からジョブごとのエントリを取り出す。足りないジョブや想定外の result は不正。"""
    if not isinstance(needs, dict):
        raise InvalidInput("needs の JSON がオブジェクトではない")
    entries: dict[str, Mapping[str, object]] = {}
    for name in EXPECTED_JOBS:
        entry = needs.get(name)
        if not isinstance(entry, dict):
            raise InvalidInput(f"needs にジョブ {name} がない")
        if entry.get("result") not in KNOWN_RESULTS:
            raise InvalidInput(f"ジョブ {name} の result が想定外: {entry.get('result')!r}")
        entries[name] = entry
    return entries


def _outputs_of(entry: Mapping[str, object], job_name: str) -> Mapping[str, object]:
    outputs = entry.get("outputs", {})
    if not isinstance(outputs, dict):
        raise InvalidInput(f"ジョブ {job_name} の outputs がオブジェクトではない")
    return outputs


def _read_boolean(outputs: Mapping[str, object], key: str) -> bool:
    value = outputs.get(key)
    if value not in ("true", "false"):
        raise InvalidInput(f"changes の出力 {key} が true / false ではない: {value!r}")
    return value == "true"


def _read_components(outputs: Mapping[str, object], key: str) -> frozenset[str]:
    value = outputs.get(key)
    if not isinstance(value, str):
        raise InvalidInput(f"changes の出力 {key} がない")
    parsed = _parse_json(value, f"changes の出力 {key}")
    is_component_list = isinstance(parsed, list) and all(
        isinstance(name, str) and name in COMPONENTS for name in parsed
    )
    if not is_component_list:
        raise InvalidInput(f"changes の出力 {key} が想定外: {value!r}")
    return frozenset(parsed)


def required_jobs(changes_outputs: Mapping[str, object]) -> frozenset[str]:
    """changes の出力から、success でなければならないジョブを決める(changes 自身を除く)。"""
    required: set[str] = set()
    if _read_boolean(changes_outputs, "ci_scripts"):
        required.add("ci-scripts")
    if _read_components(changes_outputs, "python_components"):
        required.add("python")
    if _read_boolean(changes_outputs, "web"):
        required.add("web")
    if _read_boolean(changes_outputs, "openapi"):
        required.add("openapi")
    # e2e-report が skipped のまま通ると、flaky・失敗の集計を飛ばして成功にしてしまう。
    # そのため e2e と e2e-report の両方を必須にする。
    if _read_boolean(changes_outputs, "e2e"):
        required.update(("e2e", "e2e-report"))
    if _read_components(changes_outputs, "it_components"):
        required.add("it")
    if _read_boolean(changes_outputs, "admin_real_backend"):
        required.add("admin-real-backend")
    return frozenset(required)


def evaluate(needs_json: str | None) -> Verdict:
    verdict = Verdict()
    try:
        entries = read_results(_parse_json(needs_json, "NEEDS_JSON"))
    except InvalidInput as error:
        verdict.problems.append(f"入力が不正: {error}")
        return verdict

    changes_entry = entries["changes"]
    changes_result = changes_entry["result"]
    if changes_result != "success":
        # 変更検知が失敗したら、何を実行すべきか分からない。必要なジョブを判定せず失敗にする。
        verdict.problems.append(f"changes ジョブが {changes_result}")
        verdict.rows = _rows_without_requirement(entries)
        return verdict

    try:
        changes_outputs = _outputs_of(changes_entry, "changes")
        required = required_jobs(changes_outputs)
    except InvalidInput as error:
        verdict.problems.append(f"入力が不正: {error}")
        verdict.rows = _rows_without_requirement(entries)
        return verdict

    reason = changes_outputs.get("reason")
    verdict.changes_reason = reason if isinstance(reason, str) else None
    verdict.flaky_count = _read_flaky_count(entries["e2e-report"])

    for name in EXPECTED_JOBS:
        result = str(entries[name]["result"])
        is_required = name == "changes" or name in required
        verdict.rows.append(JobRow(name, result, is_required))
        if result in ("failure", "cancelled"):
            verdict.problems.append(f"{name} ジョブが {result}")
        elif is_required and result != "success":
            verdict.problems.append(f"{name} ジョブは必要だが {result}")
    return verdict


def _rows_without_requirement(entries: Mapping[str, Mapping[str, object]]) -> list[JobRow]:
    return [JobRow(name, str(entries[name]["result"]), None) for name in EXPECTED_JOBS]


def _read_flaky_count(e2e_report_entry: Mapping[str, object]) -> str | None:
    """flaky の件数は情報として表示するだけで、成否には使わない。"""
    outputs = e2e_report_entry.get("outputs")
    if not isinstance(outputs, dict):
        return None
    value = outputs.get(FLAKY_OUTPUT_NAME)
    if not isinstance(value, str) or value == "":
        return None
    return value if value.isdecimal() else f"不明(値: {_code_span(value)})"


def _describe_requirement(row: JobRow) -> str:
    if row.required is None:
        return "-"
    return "必要" if row.required else "不要"


def _code_span(text: str) -> str:
    """Markdown が崩れないよう、1 行のコードスパンにする。

    本文にバッククォートが含まれても閉じられないよう、本文中のどの連続より長い数のバッククォートで
    囲む。囲みと本文の間の空白は、描画時に取り除かれる。
    """
    longest_backtick_run = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest_backtick_run + 1)
    return f"{fence} {' '.join(text.split())} {fence}"


def render_summary(verdict: Verdict) -> str:
    lines = [f"## CI の結果: {'成功' if verdict.passed else '失敗'}", ""]

    if verdict.problems:
        lines.append("### 失敗の理由")
        lines.extend(f"- {problem}" for problem in verdict.problems)
        lines.append("")

    if verdict.rows:
        lines.extend(["### ジョブの結果", "", "| ジョブ | 結果 | 必要か |", "| --- | --- | --- |"])
        lines.extend(
            f"| {row.name} | {row.result} | {_describe_requirement(row)} |" for row in verdict.rows
        )
        lines.append("")

    not_required_names = [row.name for row in verdict.rows if row.required is False]
    if not_required_names:
        lines.append(f"変更検知で不要と判断されたジョブ: {', '.join(not_required_names)}")
        lines.append("")

    if verdict.changes_reason:
        lines.append(f"変更検知の判定理由: {_code_span(verdict.changes_reason)}")
        lines.append("")

    if verdict.flaky_count is not None:
        lines.append(f"flaky(リトライで成功した E2E)の件数: {verdict.flaky_count}")
        lines.append("")

    return "\n".join(lines)


def main(env: Mapping[str, str]) -> int:
    verdict = evaluate(env.get("NEEDS_JSON"))
    summary = render_summary(verdict)

    summary_path = env.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary_file:
            summary_file.write(summary + "\n")
    else:
        print(summary)

    for problem in verdict.problems:
        print(f"::error::{problem}", file=sys.stderr)
    return 0 if verdict.passed else 1


if __name__ == "__main__":
    sys.exit(main(os.environ))
