"""テスト用の自己署名証明書(TLS の検証の確認用)。`openssl` コマンドで、テストごとに作る。

証明書は、127.0.0.1 の IP アドレスを SAN に持つ(ホスト名の検証が通る)。自己署名なので、
同じ証明書を CA(信頼する証明書)として渡すと検証が通り、別の証明書を渡すと失敗する。
"""

import shutil
import ssl
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest


@dataclass(frozen=True)
class SelfSignedCertificate:
    certificate_path: Path
    private_key_path: Path

    def server_context(self) -> ssl.SSLContext:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(self.certificate_path, self.private_key_path)
        return context


def make_self_signed_certificate(directory: Path, name: str) -> SelfSignedCertificate:
    if shutil.which("openssl") is None:
        pytest.skip("openssl コマンドがないので、テスト用の証明書を作れない")
    certificate_path = directory / f"{name}.crt"
    private_key_path = directory / f"{name}.key"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:prime256v1",
            "-nodes",
            "-days",
            "1",
            "-subj",
            f"/CN={name}",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-keyout",
            str(private_key_path),
            "-out",
            str(certificate_path),
        ],
        check=True,
        capture_output=True,
    )
    return SelfSignedCertificate(certificate_path, private_key_path)
