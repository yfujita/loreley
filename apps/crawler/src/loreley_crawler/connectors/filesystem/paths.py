"""パスの結合と、ルートの内外の判定(FS 設計書 4.2・9.1)。"""

import posixpath


def join_path(base: str, name: str) -> str:
    """`root` が `/` のときに `//name` にしない結合。"""
    return f"{base.rstrip('/')}/{name}"


def is_inside(root_real: str, real_path: str) -> bool:
    """`real_path` が `root_real` と等しいか、その配下か。`root_real` が `/` ならすべて内。"""
    return posixpath.commonpath([root_real, real_path]) == root_real


def is_real_path_allowed(
    real_path: str, *, root_real: str, relative_path: str, follow_symlinks: bool
) -> bool:
    """`root` からの相対パス `relative_path` の実パスが `real_path` のとき、開いてよいか(4.7)。

    リンクをたどらない設定では、途中にも最後にもリンクがないこと。たどる設定では、`root` の中。
    """
    if follow_symlinks:
        return is_inside(root_real, real_path)
    return real_path == join_path(root_real, relative_path)
