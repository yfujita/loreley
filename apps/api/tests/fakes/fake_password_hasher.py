"""Argon2 を使わない `PasswordHasher`(テストを速くする)。本物は `test_passwords.py` で確かめる。"""


class FakePasswordHasher:
    def __init__(self) -> None:
        # `verify` に渡されたハッシュ(順)。`None` はダミーの照合。
        self.verified: list[str | None] = []

    def hash(self, password: str) -> str:
        return f"hashed:{password}"

    def verify(self, password_hash: str | None, password: str) -> bool:
        self.verified.append(password_hash)
        return password_hash == self.hash(password)
