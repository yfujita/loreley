"""OpenAPI JSON の書き出し(型生成の入力。A 5.4。SD' 8)。

起動: `python -m loreley_api.search.openapi_export <出力パス>`

サーバーを起動せず、外部にも接続しない(OpenSearch・環境変数の設定は要らない)。OpenAPI の
生成は、ルートの定義と DTO だけから決まり、サービスを呼ばないので、どこにもつながらない代役の
依存で `create_search_app` を組み立てる。外側のアプリの `app.openapi()` にはサブアプリのスキーマが
集約されないので、サブアプリから生成する。

`LORELEY_API_OPENAPI_ENABLED`(実行時の公開)とは関係なく、いつでも書き出せる。書き出した JSON は
`apps/web/openapi/search-v1.json` としてリポジトリにコミットし、Search View の型生成の入力にする
(Search View のフロントエンド設計 5.2。SFE-P-7)。書き出しと再生成の差分検査は `apps/web` の
`npm run gen:api`・`npm run gen:api:check` が行う。
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NoReturn, cast

from loreley_api.common.concurrency import BlockingRunner
from loreley_api.infrastructure.opensearch import (
    DocumentsReader,
    JobsReader,
    SearchIndexReader,
    SourcesReader,
)
from loreley_api.search.app import create_search_app
from loreley_api.search.dependencies import (
    SearchDependencies,
    SearchReaders,
    build_search_dependencies,
)


class _Unconnected:
    """どこにも接続しない代役。OpenAPI の生成では呼ばれないので、呼ばれたら失敗させる。"""

    def __getattr__(self, name: str) -> NoReturn:
        # `copy`・`inspect` などが探すダンダー名(`__deepcopy__` など)は、存在しないものとして扱う。
        if name.startswith("__"):
            raise AttributeError(name)
        raise RuntimeError(f"the OpenAPI export does not connect anywhere: {name}")


def _build_unconnected_dependencies() -> SearchDependencies:
    unconnected = _Unconnected()
    return build_search_dependencies(
        BlockingRunner(),
        SearchReaders(
            documents=cast(DocumentsReader, unconnected),
            sources=cast(SourcesReader, unconnected),
            jobs=cast(JobsReader, unconnected),
            search_index=cast(SearchIndexReader, unconnected),
        ),
    )


def build_openapi_schema() -> dict[str, Any]:
    """Search API の OpenAPI(サブアプリから生成する)。"""
    return create_search_app(_build_unconnected_dependencies()).openapi()


def render_openapi_json() -> str:
    """キーを並べ替え、インデントを固定した JSON(同じコードなら、毎回同じ文字列。末尾は改行)。"""
    return json.dumps(build_openapi_schema(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m loreley_api.search.openapi_export",
        description="Write the Search API OpenAPI JSON. It does not connect anywhere.",
    )
    parser.add_argument("output_path", type=Path, help="the file to write (overwritten)")
    arguments = parser.parse_args(argv)
    arguments.output_path.write_text(render_openapi_json(), encoding="utf-8")


if __name__ == "__main__":
    main()
