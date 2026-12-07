"""契約の数値(S 2.7)と ID の正規表現(S 2.4)。

値の正本は S 2.7(契約)。設定の仮値(検索フィールドの重み・ハイライト・同時実行の上限)は、
使う側(`query/fields.py`・`query/highlight.py`・`common/concurrency.py`)に置く(SC 9.3)。
"""

import re

DEFAULT_LIMIT = 10
MIN_LIMIT = 1
MAX_LIMIT = 100

# `offset + limit` の上限。OpenSearch の `index.max_result_window` の既定に合わせた(超過は 400)。
MAX_RESULT_WINDOW = 10_000

# `q` の最大長(コードポイント。前後の空白を除き NFC にした後)。
MAX_KEYWORD_LENGTH = 256

MAX_SOURCE_IDS = 50

MIN_OFFSET = 0
# int64 の最大値。これを超える `offset` も、型の違反ではなく範囲の違反にする(S 2.4)。
MAX_OFFSET = 9_223_372_036_854_775_807

DEFAULT_MAX_LENGTH = 10_000
MIN_MAX_LENGTH = 1
MAX_MAX_LENGTH = 100_000

# `digest` の 1 断片の最大長(コードポイント)。契約の上限(S 2.7)。
# 上げるのは `v2`、下げるのは互換(S 2.3)。
MAX_DIGEST_FRAGMENT_LENGTH = 300

# いずれも全体一致で使う(`fullmatch`。末尾の改行も不一致。S 2.4)。
SOURCE_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}")
DOCUMENT_ID_PATTERN = re.compile(r"[0-9a-f]{64}")
