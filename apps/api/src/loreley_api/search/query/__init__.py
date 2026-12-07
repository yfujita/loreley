"""検索クエリの組み立て(純粋。SC 4・5)。

拡張点は 4 つの定数・関数(`fields`・`filters`・`sorting`・`highlight`)で、抽象クラスは作らない
(SC 4.10)。`builder.build_search_body` は公開の純粋関数で、評価用のスクリプトも同じ関数で本文を
作れる(SC 13.8)。入口は、各モジュールを直接 import する(まとめて再公開しない)。
"""
