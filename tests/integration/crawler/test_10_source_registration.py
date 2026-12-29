"""CIT-10: データソース設定の登録(`POST /sources`)。

目的:
    データソース設定の登録が、実 OpenSearch の `loreley-sources`(`dynamic: strict`)に受け入れられ、
    保存した内容を応答として返すこと。同じ内容の再送は 200 で、不正な設定は 400、設定のないソースへの
    クロール起動は 404 になること。単体テストの fake はマッピングを持たず、strict に拒否される書き込みを
    検出できない。

参照する設計書の章:
    - crawler-api-v0.6.md 3.3(エラー形式)、4.1(クロール起動。404)、4.4.2(設定の登録。201・200)
    - crawler-architecture-v0.6.md 3.1・3.2(`loreley-sources` の項目)
    - connector-file-system-v0.3.md 2 章(`connector_config`。未知の項目は `config_invalid`)
    - apps/crawler/README.md 5 章(API)、9 章(`loreley-sources` の索引定義)

扱うシナリオ: CIT-10
"""

from support import (
    CrawlerApi,
    OpenSearchProbe,
    SourceDirectory,
    expect_error,
    expect_json,
    parse_instant,
    register_source,
    run_source_delete,
    source_settings,
    update_settings,
    wait_for_lock_released,
)

# 前後の空白・改行を含む説明。Crawler は値をそのまま保存する(空白の除去・長さの上限は Admin API の責務。
# crawler-api 4.4.1)。
DESCRIPTION = " 社内規程の PDF\n  毎週更新される。 "


def fetch_registration_id(opensearch: OpenSearchProbe, source_id: str) -> str:
    stored = opensearch.fetch_source_config(source_id)
    assert stored is not None, "the source configuration must be stored in loreley-sources"
    registration_id = stored.get("registration_id")
    assert isinstance(registration_id, str) and registration_id, (
        f"a registered source must have a registration_id: {stored}"
    )
    return registration_id


def fetch_stored_settings(opensearch: OpenSearchProbe, source_id: str) -> dict[str, object]:
    """保存した文書から、応答に含めない `registration_id` を除いたもの。"""
    fetch_registration_id(opensearch, source_id)
    stored = opensearch.fetch_source_config(source_id) or {}
    return {name: value for name, value in stored.items() if name != "registration_id"}


def test_register_source_is_stored_and_a_resend_is_accepted_as_is(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    source_id: str,
    source_directory: SourceDirectory,
) -> None:
    """【何を確認するか】
    `POST /sources` が 201 で設定を返し、`loreley-sources` に strict マッピングのまま保存されること。
    同じ内容の再送は 200 で、同じ設定を返すこと。

    【前提と手順】
    前提: 一意な `source_id`(`connector_type` は `file_system`。`filesystem` は 400)。
    手順: 登録する → `loreley-sources` を直接読む → 同じ本文で再送する。

    【期待する結果とその根拠】
    - 201。本文は、送った項目に `status: active` と `updated_at` を加えたもの(api 4.4.2)。
    - `loreley-sources` の ID `{source_id}` の文書が、同じ値を持つ(`schedule_cron`・`description` は
      省略なので null)。
      strict マッピングが Crawler の書き込み項目(応答の 10 項目と `registration_id`)をすべて受け入れた証拠になる。受け入れなければ、
      Crawler は 500 を返し、この手順は 201 にならない。
    - 再送は 200 で、`updated_at` を含めて同じ設定(同じ内容の登録は冪等。api 4.4.2)。

    【fake では確認できず実機で確認する点】
    実際の strict マッピングへの書き込み、`create`(存在しない場合だけ成功)の実際の動作。
    """
    request_body = source_settings(source_id, source_directory)

    # 登録する
    created = expect_json(crawler_api.register_source(request_body), 201)

    expected_fields = {
        **request_body,
        "schedule_cron": None,
        "description": None,
        "status": "active",
    }
    for name, expected_value in expected_fields.items():
        assert created[name] == expected_value, (
            f"the response must echo {name}={expected_value!r}: {created}"
        )
    assert "updated_at" in created, f"the response must have updated_at: {created}"

    # loreley-sources を直接読む(Crawler の応答だけに頼らない)
    stored = fetch_stored_settings(opensearch, source_id)
    assert stored == created, f"the stored document must equal the response: {stored} / {created}"

    # 同じ内容で再送する
    resent = expect_json(crawler_api.register_source(request_body), 200)

    assert resent == created, (
        f"a resend of the same content must return the same settings: {resent}"
    )


def test_register_source_with_a_description_is_stored_and_compared_on_resend(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    source_id: str,
    source_directory: SourceDirectory,
) -> None:
    """【何を確認するか】
    説明(`description`)つきの登録が、strict マッピングの `loreley-sources` に保存され、応答に説明が
    入ること。同じ内容の再送は 200、説明だけが違う再送(省略を含む)は 409 になること。

    【前提と手順】
    前提: 一意な `source_id`。説明は、前後の空白と改行を含む文字列(Crawler は値をそのまま保存する)。
    手順: 説明つきで登録する → `loreley-sources` を直接読む → 同じ本文で再送する → 説明だけ変えた本文、
    説明を省いた本文で再送する。

    【期待する結果とその根拠】
    - 201。応答の `description` は送った文字列そのまま。`loreley-sources` の文書も応答と同じ。
    - 同じ本文の再送は 200 で、`updated_at` を含めて同じ設定(冪等)。
    - 説明だけが違う再送は 409 `source_already_exists`・`details.status=active`。説明の省略は null として
      比べるので、説明のある設定への省略した再送も 409(内容の比較に説明を含める。api 4.4.2)。

    【fake では確認できず実機で確認する点】
    `description`(`text`・`index: false`)を持つ実際の strict マッピングへの書き込みと、保存した値が
    そのまま読み戻されること。
    """
    request_body = source_settings(source_id, source_directory, description=DESCRIPTION)

    # 説明つきで登録する
    created = expect_json(crawler_api.register_source(request_body), 201)

    assert created["description"] == DESCRIPTION, f"the response must echo description: {created}"
    stored = fetch_stored_settings(opensearch, source_id)
    assert stored == created, f"the stored document must equal the response: {stored} / {created}"

    # 同じ内容で再送する
    resent = expect_json(crawler_api.register_source(request_body), 200)
    assert resent == created, (
        f"a resend of the same content must return the same settings: {resent}"
    )

    # 説明だけが違う再送は、内容の違いとして 409 になる
    for label, different_body in {
        "a different description": {**request_body, "description": "別の説明"},
        "an omitted description": {
            name: value for name, value in request_body.items() if name != "description"
        },
    }.items():
        response = crawler_api.register_source(different_body)
        expect_error(response, 409, "source_already_exists")
        assert response.json()["error"]["details"] == {"status": "active"}, (
            f"{label}: details must carry the existing status: {response.text}"
        )
    assert fetch_stored_settings(opensearch, source_id) == created, (
        "a rejected re-registration must not change the stored settings"
    )


def test_update_source_replaces_the_description_and_a_same_update_is_unchanged(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    source_id: str,
    source_directory: SourceDirectory,
) -> None:
    """【何を確認するか】
    `PUT /sources/{source_id}` が説明を全置換で更新すること(足す・変える・null にする・省略で null)。
    同じ内容の更新は書き込まず(`updated_at` が動かない)、説明だけの変更は書き込む(`updated_at` が進む)
    こと。

    【前提と手順】
    前提: 説明なしで登録した一意な `source_id`。
    手順: (1) 説明を足して更新 (2) 同じ本文で更新 (3) 説明だけ変えて更新 (4) `description: null` で更新
    (5) 説明を足してから、`description` を省いて更新。各手順で応答と `loreley-sources` を読む。

    【期待する結果とその根拠】
    - いずれも 200 で、応答と保存値の `description` が送った値(省略・null は null)。更新は全置換なので、
      省略は null への上書きになる(api 4.4.3)。
    - (1)(3)(4)(5)は、設定が変わるので `updated_at` が進む。(2)は、現在の設定と等しいので書き込まず、
      `updated_at` は変わらない(説明も比較に含める。api 4.4.2・4.4.3)。

    【fake では確認できず実機で確認する点】
    実 OpenSearch の `loreley-sources` への説明の上書きと、読み戻した説明が比較に使われること。
    """
    registered = register_source(crawler_api, source_directory)
    assert registered["description"] is None, f"a source without a description: {registered}"

    def update(overrides: dict[str, object]) -> dict[str, object]:
        body = update_settings(source_id, source_directory, **overrides)
        updated = expect_json(crawler_api.update_source(source_id, body), 200)
        assert fetch_stored_settings(opensearch, source_id) == updated, (
            f"the stored document must equal the response: {updated}"
        )
        return dict(updated)

    # (1) 説明を足す
    with_description = update({"description": DESCRIPTION})
    assert with_description["description"] == DESCRIPTION, f"(1) must set it: {with_description}"
    assert parse_instant(str(with_description["updated_at"])) > parse_instant(
        registered["updated_at"]
    ), f"(1) a changed description must advance updated_at: {with_description}"

    # (2) 同じ内容で更新する: 書き込まない
    unchanged = update({"description": DESCRIPTION})
    assert unchanged == with_description, f"(2) the same update must not write: {unchanged}"

    # (3) 説明だけを変える
    changed = update({"description": "別の説明"})
    assert changed["description"] == "別の説明", f"(3) must replace it: {changed}"
    assert parse_instant(str(changed["updated_at"])) > parse_instant(
        str(with_description["updated_at"])
    ), f"(3) a changed description must advance updated_at: {changed}"

    # (4) null にする
    cleared = update({"description": None})
    assert cleared["description"] is None, f"(4) null must clear it: {cleared}"
    assert parse_instant(str(cleared["updated_at"])) > parse_instant(str(changed["updated_at"])), (
        f"(4) clearing the description must advance updated_at: {cleared}"
    )

    # (5) 省略は null への上書き(全置換)
    update({"description": DESCRIPTION})
    omitted_body = update_settings(source_id, source_directory)
    assert "description" not in omitted_body, "the body must omit description"
    omitted = expect_json(crawler_api.update_source(source_id, omitted_body), 200)
    assert omitted["description"] is None, f"(5) an omitted description must become null: {omitted}"
    stored = opensearch.fetch_source_config(source_id)
    assert stored is not None and stored["description"] is None, (
        f"(5) the stored description must be null: {stored}"
    )


def test_the_registration_id_changes_only_when_the_source_is_registered_anew(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    source_id: str,
    source_directory: SourceDirectory,
) -> None:
    """【何を確認するか】
    `registration_id` が、同じ内容の再送と更新では変わらず、削除して同じ `source_id` で登録し直すと
    変わること。`api` は利用者の閲覧権限をこの値に結び付ける(認証・認可の設計書 3.3)。

    【前提と手順】
    前提: 一意な `source_id`。
    手順: 登録 → 同じ本文で再送 → 更新 → ソース削除ジョブの完了を待つ → 登録し直す。各手順の後で
    `loreley-sources` を読む。

    【期待する結果とその根拠】
    再送と更新の後は同じ値、登録し直した後は違う値。

    【fake では確認できず実機で確認する点】
    strict マッピングが `registration_id` を受け付け、実際の更新・削除ジョブを通して値が保たれること。
    """
    register_source(crawler_api, source_directory)
    first = fetch_registration_id(opensearch, source_id)

    expect_json(crawler_api.register_source(source_settings(source_id, source_directory)), 200)
    assert fetch_registration_id(opensearch, source_id) == first

    updated = update_settings(source_id, source_directory, description="更新後")
    expect_json(crawler_api.update_source(source_id, updated), 200)
    assert fetch_registration_id(opensearch, source_id) == first

    run_source_delete(crawler_api, opensearch, source_id)
    wait_for_lock_released(opensearch, source_id)
    register_source(crawler_api, source_directory)

    assert fetch_registration_id(opensearch, source_id) != first


def test_register_source_rejects_an_unknown_connector_config_item(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    source_id: str,
    source_directory: SourceDirectory,
) -> None:
    """【何を確認するか】
    `connector_config` に未知の項目があると 400 `config_invalid` になり、設定が保存されないこと。

    【前提と手順】
    前提: 一意な `source_id`。
    手順: 未知の項目(`rooot`)を足した `connector_config` で登録する。

    【期待する結果とその根拠】
    400 `config_invalid`(Connector の `validate_config` が返す違反。api 3.3・表の `config_invalid`)。
    綴りの誤りを見逃さないための拒否(FS 設計書 2 章)。`loreley-sources` に文書は作られない。
    `invalid_request` ではない(`invalid_request` は本文の形式の不正。例: 未知の `connector_type`)。

    【fake では確認できず実機で確認する点】
    実際の HTTP 経路で、Connector の検証が登録より前に働くこと(拒否された設定が OpenSearch に残らない)。
    """
    request_body = source_settings(source_id, source_directory)
    request_body["connector_config"] = {"root": source_directory.container_root, "rooot": "typo"}

    # 未知の項目つきで登録する
    response = crawler_api.register_source(request_body)

    expect_error(response, 400, "config_invalid")
    assert opensearch.fetch_source_config(source_id) is None, (
        "a rejected configuration must not be stored"
    )


def test_start_crawl_of_an_unregistered_source_is_rejected_with_404(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, source_id: str
) -> None:
    """【何を確認するか】
    設定のない `source_id` へのクロール起動が 404 `source_config_not_found` になり、ジョブ記録・ロックが
    作られないこと。

    【前提と手順】
    前提: 一意な `source_id`(登録しない)。
    手順: `POST /sources/{source_id}/crawl-jobs` を呼ぶ。

    【期待する結果とその根拠】
    404 `source_config_not_found`(api 4.1。受付は、設定を読んで、なければロックを取る前に拒否する)。
    したがって `loreley-jobs` にこの `source_id` のジョブ記録とロック文書は作られない。

    【fake では確認できず実機で確認する点】
    実 OpenSearch の ID 指定の取得が「文書なし」(404 の `found: false`)を返したとき、Crawler がそれを
    「設定なし」として扱い、500 や 503 にしないこと。
    """
    # 登録していないソースのクロールを起動する
    response = crawler_api.start_crawl(source_id)

    expect_error(response, 404, "source_config_not_found")
    assert opensearch.job_records_of(source_id) == [], "no job record may be created"
    assert opensearch.fetch_lock(source_id) is None, "no lock may be taken"
