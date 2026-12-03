"""`OpenSearchRequestRelay` の TLS の検証(HTTPS のローカルスタブ。自己署名の証明書を CA にする)。

`verify_certs`・`ca_certs` の設定が、実際の検証に効くことを確かめる(読み取り用クライアントと同じ
CA で検証できないと、EP-15 だけ 503 になる)。
"""

from collections.abc import Iterator
from dataclasses import replace

import pytest

from loreley_api.infrastructure.opensearch import (
    OpenSearchConnectionConfig,
    OpenSearchRequestRelay,
    RelayUnavailableError,
    resolve_ca_certs,
)
from tests.api_config import make_api_config
from tests.fakes.local_http_server import LocalHttpServer, StubReply, local_http_server
from tests.fakes.self_signed_certificate import (
    SelfSignedCertificate,
    make_self_signed_certificate,
)

TIMEOUT_SECONDS = 2.0


@pytest.fixture(scope="module")
def server_certificate(tmp_path_factory: pytest.TempPathFactory) -> SelfSignedCertificate:
    return make_self_signed_certificate(tmp_path_factory.mktemp("server-tls"), "server")


@pytest.fixture(scope="module")
def other_certificate(tmp_path_factory: pytest.TempPathFactory) -> SelfSignedCertificate:
    return make_self_signed_certificate(tmp_path_factory.mktemp("other-tls"), "other")


@pytest.fixture
def https_server(server_certificate: SelfSignedCertificate) -> Iterator[LocalHttpServer]:
    with local_http_server(server_certificate.server_context()) as stub:
        stub.set_default_reply(StubReply(200, b'{"tagline": "tls"}'))
        yield stub


def make_config(url: str, **overrides: object) -> OpenSearchConnectionConfig:
    config = replace(
        make_api_config().opensearch,
        url=url,
        username=None,
        password=None,
        request_timeout_seconds=TIMEOUT_SECONDS,
    )
    return replace(config, **overrides)


def relay_for(
    server: LocalHttpServer, *, verify_certs: bool, ca_certs_path: str | None
) -> OpenSearchRequestRelay:
    config = make_config(server.url, verify_certs=verify_certs, ca_certs_path=ca_certs_path)
    return OpenSearchRequestRelay(config, ca_certs=resolve_ca_certs(config))


def test_the_server_certificate_is_trusted_when_it_is_given_as_the_ca(
    https_server: LocalHttpServer, server_certificate: SelfSignedCertificate
) -> None:
    relay = relay_for(
        https_server, verify_certs=True, ca_certs_path=str(server_certificate.certificate_path)
    )

    response = relay.get("/", None)
    relay.close()

    assert (response.status, response.body) == (200, '{"tagline": "tls"}')


def test_a_certificate_not_signed_by_the_given_ca_is_an_unavailable_error(
    https_server: LocalHttpServer, other_certificate: SelfSignedCertificate
) -> None:
    relay = relay_for(
        https_server, verify_certs=True, ca_certs_path=str(other_certificate.certificate_path)
    )

    with pytest.raises(RelayUnavailableError):
        relay.get("/", None)
    relay.close()

    assert https_server.requests == []  # 検証に失敗したので、要求は届いていない


def test_a_self_signed_certificate_is_rejected_by_the_default_ca(
    https_server: LocalHttpServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)
    relay = relay_for(https_server, verify_certs=True, ca_certs_path=None)

    with pytest.raises(RelayUnavailableError):
        relay.head("/")
    relay.close()

    assert https_server.requests == []


def test_the_default_ca_follows_ssl_cert_file_as_the_read_client_does(
    https_server: LocalHttpServer,
    server_certificate: SelfSignedCertificate,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SSL_CERT_FILE", str(server_certificate.certificate_path))
    relay = relay_for(https_server, verify_certs=True, ca_certs_path=None)

    response = relay.get("/", None)
    relay.close()

    assert response.status == 200


@pytest.mark.filterwarnings("ignore::urllib3.exceptions.InsecureRequestWarning")
def test_a_certificate_is_not_verified_when_verify_certs_is_false(
    https_server: LocalHttpServer, other_certificate: SelfSignedCertificate
) -> None:
    relay = relay_for(
        https_server, verify_certs=False, ca_certs_path=str(other_certificate.certificate_path)
    )

    response = relay.get("/", None)
    relay.close()

    assert response.status == 200


def test_the_verification_settings_are_those_of_the_pool(
    server_certificate: SelfSignedCertificate,
) -> None:
    """通信なしの確認: 検証の有無と CA が、プールの設定に写る。"""
    ca_path = str(server_certificate.certificate_path)
    verified = OpenSearchRequestRelay(
        make_config("https://opensearch.invalid:9200", verify_certs=True), ca_certs=ca_path
    )
    unverified = OpenSearchRequestRelay(
        make_config("https://opensearch.invalid:9200", verify_certs=False), ca_certs=ca_path
    )

    assert verified._pool.connection_pool_kw["cert_reqs"] == "CERT_REQUIRED"
    assert verified._pool.connection_pool_kw["ca_certs"] == ca_path
    assert unverified._pool.connection_pool_kw["cert_reqs"] == "CERT_NONE"
    verified.close()
    unverified.close()
