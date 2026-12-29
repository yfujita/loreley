from dataclasses import dataclass, field


@dataclass(frozen=True)
class AuthStoreConfig:
    """利用者と資格情報の索引への接続設定。値の検証は `config.py` が済ませている。

    CA の証明書のパスは、ほかの接続と同じ決め方にするため、`create_auth_store` の引数で受ける。
    """

    url: str
    username: str | None
    # `repr` に出さない(ログ・例外のメッセージへの混入を防ぐ)。
    password: str | None = field(repr=False)
    verify_certs: bool
    users_index: str
    sessions_index: str
