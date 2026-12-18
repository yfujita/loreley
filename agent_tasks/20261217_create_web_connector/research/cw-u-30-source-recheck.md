# CW-U-30 R7: 設計書の外部仕様の値を、原文で再確認した結果

- 調査日: 2026-12-18
- このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。
- 依頼の要旨: `connector-web-v0.4.md` の 4.2(固定の拒否範囲)・5.2(URL の正規化)・CW-K-23/28/29・CW-U-30 に書いた外部仕様の値を、実装でコードに書く前に、一次情報の原文で確かめる。前回の `research/cw-u-30-checks.md` は要約経由・未確認が残っていたので、その続き。
- 対象バージョン: IANA IPv4 Special-Purpose Address Registry(ページの Last Updated: 2026-12-08)、IANA IPv6 Special-Purpose Address Registry(Last Updated: 2025-10-09)、WHATWG URL Standard(Living Standard。取得時点の全文 190743 文字)と `url.bs`(main。166856 文字)、各クラウドの 2026-12 時点の公式ページ。
- 重要な注意(取得方法の限界): `WebFetch` は別モデルによる要約を返し、1 回の引用は約 125 文字までに制限される。このため、以下の引用は短い断片で、手順の全文の転載ではない。表の値(IANA)は、HTML 版と CSV 版の 2 経路で一致を確かめた。WHATWG の手順は `url.spec.whatwg.org` の本文と `url.bs` の 2 経路で、`\` の有無が一致した。HTML のソースを直接目視したわけではない。

## 結論

止めた理由: 4 論点すべてに、公式の原文(を返す取得)による根拠が付いた(1 周目で全論点が充足)。

1. **IANA `192.0.0.0/24`**: 設計書 4.2 の「Forwardable・Globally Reachable が False」は原文の行と一致する。ただし「例外は `.9`・`.10`」は不完全。同じレジストリに `192.0.0.0/29`(Forwardable が True)・`192.0.0.8/32`(Source が True)・`192.0.0.170/32, 192.0.0.171/32`(Reserved-by-Protocol が True)の行もある。結論(`/24` 全体を拒否)は変わらない。設計書の文の直しを提案する(下の「設計書との食い違い」D1)。
2. **クラウドの特別アドレス**: Azure `168.63.129.16`(公式本文で確認。IANA の IPv4 レジストリのどの行にも含まれない)、GCP `fd20:ce::254`(IPv6 のみのインスタンス用と明記)、OCI `fd00:c1::a9fe:a9fe`(IPv6 のみの VNIC 用と明記)を、公式ページの原文で確認した。設計書の記述と食い違いはない。
3. **AWS `fd00:ec2::253`・`fd00:ec2::123`**: 確認できた。`::253` は Route 53 Resolver(Amazon DNS サーバ。VPC User Guide)、`::123` は Amazon Time Sync Service の NTP(EC2 User Guide。Nitro ベースのインスタンスのみ)。設計書の「未確認」は更新できる(D3)。ただし EC2 User Guide の「Link-local addresses」の節には、これら IPv6 アドレスの記載はない(IPv4 のみ列挙)。
4. **WHATWG の `\`**: special URL(`ftp`・`file`・`http`・`https`・`ws`・`wss`)で `\` を `/` と同じに扱うのは、スキーム直後の区切り・authority/host の終端・相対参照・path の区切りだけ。query state・fragment state の手順に `\` は現れない。設計書 CW-K-28 の内容(`?`・`#` より前だけ `\` → `/`)は WHATWG と食い違わない。前回未確認だった「クエリの `\` は符号化されるか」は、**符号化されない**(query percent-encode set に `\` が無い)と確認できた。つまり、設計書がクエリの `\` を `%5C` にするのは WHATWG とは違う、独自の選択である(D2)。

## 論点ごとの根拠

### 論点 1: IANA `192.0.0.0/24` の行と例外

出典: IANA IPv4 Special-Purpose Address Registry(HTML: `https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml`、CSV: `.../iana-ipv4-special-registry-1.csv`)。列の順序(HTML の原文のまま): Address Block / Name / RFC / Allocation Date / Termination Date / Source / Destination / Forwardable / Globally Reachable / Reserved-by-Protocol。

`192.0.0.` で始まる行(HTML の表と CSV の両方で、値は一致):

| Address Block | Name | Source | Destination | Forwardable | Globally Reachable | Reserved-by-Protocol |
|---|---|---|---|---|---|---|
| `192.0.0.0/24 [2]` | IETF Protocol Assignments(RFC 6890, Section 2.1) | False | False | False | False | False |
| `192.0.0.0/29` | IPv4 Service Continuity Prefix(RFC 7335) | True | True | **True** | False | False |
| `192.0.0.8/32` | IPv4 dummy address(RFC 7600) | True | False | False | False | False |
| `192.0.0.9/32` | Port Control Protocol Anycast(RFC 7723) | True | True | True | **True** | False |
| `192.0.0.10/32` | Traversal Using Relays around NAT Anycast(RFC 8155) | True | True | True | **True** | False |
| `192.0.0.170/32, 192.0.0.171/32` | NAT64/DNS64 Discovery(RFC 8880; RFC 7050) | False | False | False | False | **True** |

- 脚注 [2](`/24` の行だけに付く)の原文: 「Not useable unless by virtue of a more specific reservation.」
- `192.0.0.192` の個別の行は無い(`192.0.0.` で始まる行は上の 7 つのアドレス・ブロック)。したがって `192.0.0.192` は `/24` の行(すべて False)に当たる。
- CSV 取得の注: 取得ツールの引用長の制限で、ヘッダ行と `.170/.171` の行は CSV では返らなかった。この 2 つは HTML の表の側の値による。
- 結論(設計書 4.2 との照合): 設計書の「`192.0.0.0/24`: IANA の「IETF Protocol Assignments」で、Forwardable・Globally Reachable が False」は一致する。「例外は `192.0.0.9/32`・`192.0.0.10/32` の Anycast」は、Globally Reachable の例外としては正しいが、Forwardable の例外には `192.0.0.0/29` も入る。詳しくは D1。
- 確度: 確認済み(公式。HTML と CSV の 2 経路で一致)。

関連(同じレジストリの原文、参考): `100.64.0.0/10` Shared Address Space は Source・Destination・Forwardable が True、Globally Reachable が False。`169.254.0.0/16` Link Local は Source・Destination が True、Forwardable・Globally Reachable が False、Reserved-by-Protocol が True。`168.63.0.0/16` や `168.0.0.0/8` を含め、`168.63.129.16` を含む行は無い(26 行のアドレス・ブロックの一覧で確認)。

### 論点 2: Azure・GCP・OCI の IPv6 メタデータなど

| アドレス | 出典(URL・場所) | 原文の引用 | 結論 | 確度 |
|---|---|---|---|---|
| `168.63.129.16`(Azure) | Microsoft Learn「Azure IP Address 168.63.129.16 Overview」`https://learn.microsoft.com/en-us/azure/virtual-network/what-is-ip-address-168-63-129-16`(`updated_at: 2026-03-12`)。冒頭と「Scope of Azure IP address 168.63.129.16」節 | 「is a virtual public IP address that facilitates communication channels to Azure platform resources」「The public IP address 168.63.129.16 is used in all regions and all national clouds. Microsoft owns this special public IP address and it doesn't change.」「The virtual machine Agent requires outbound communication over ports 80/tcp and 32526/tcp with WireServer (168.63.129.16).」。用途の箇条書き: VM Agent の Ready 通知、DNS(filtered name resolution)、Load Balancer のヘルス プローブ、DHCP、PaaS ロールの Guest Agent heartbeat | 設計書 4.2 の「Azure が所有する『virtual public IP address』で、WireServer(ポート 80・32526)・DNS・ロードバランサのヘルス確認・DHCP に使われ、全リージョンで共通」と一致。さらに同ページに `curl http://168.63.129.16/?comp=versions` の例があり、HTTP で応答する | 確認済み(公式。本文がそのまま返った) |
| `168.63.129.16` は IANA の特別用途に無い | 論点 1 の IANA IPv4 レジストリ(全 26 行) | `168.63.129.16` を含む行は無い | 設計書の「IANA の特別用途のレジストリに載らない通常の公開アドレス空間」と一致。なお「プライベート・グローバルの区別では拒否できない」は、Python の `ipaddress` を実行していないので、引き続き解釈 | 確認済み(登録なし)/ 解釈(Python の挙動) |
| `fd20:ce::254`(GCP) | Google Cloud「View and query VM metadata」`https://docs.cloud.google.com/compute/docs/metadata/querying-metadata` の「Metadata server endpoints」と「Parts of a metadata request」 | 「The IPv6 address (only for IPv6-only instances): `http://fd20:ce::254/computeMetadata/v1`」(HTTPS 版も同じ「only for IPv6-only instances」)。ページに更新日の表示は無かった | 設計書の「GCP の `fd20:ce::254`(IPv6 のみのインスタンス用)」と一致 | 確認済み(公式) |
| `fd00:c1::a9fe:a9fe`(OCI) | Oracle「Getting Instance Metadata」`https://docs.oracle.com/iaas/Content/Compute/Tasks/gettingmetadata.htm` の冒頭 | 「an HTTP endpoint listening on 169.254.169.254 for IPv4 and dual stack VNICs while listening on fd00:c1::a9fe:a9fe on IPv6-only VNICs」。IPv6 のみの VNIC の例: `curl ... http://[fd00:c1::a9fe:a9fe]/opc/v2/instance/` | 設計書の「OCI の `fd00:c1::a9fe:a9fe`(IPv6 のみの VNIC 用)」と一致 | 確認済み(公式) |
| `192.0.0.192`(Oracle 旧 Compute Classic) | Oracle「Retrieving Instance Metadata」`https://docs.oracle.com/en/cloud/iaas/compute-iaas-cloud/stcsg/retrieving-instance-metadata.html`。パンくず「Using Oracle Cloud Infrastructure Compute Classic > Managing Instances > Retrieving Instance Metadata」 | 「The predefined instance metadata fields are stored at `http://192.0.0.192/{version}/metadata`.」「User-defined instance attributes are stored within the instance at `http://192.0.0.192/latest/user-data`.」。「legacy / deprecated」の注記は取得した範囲では無かった | 設計書の「Oracle の旧 Compute Classic のメタデータ `192.0.0.192`」と一致。現行 OCI のページ(上の行)には `192.0.0.192` が現れなかった(取得した範囲では確認できなかった。「現行 OCI の `192.0.0.192` の記載は無い」の断定は、取得ツールの回答に基づく) | 確認済み(公式) |
| IPv6 の IANA | IANA IPv6 Special-Purpose Address Registry `https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml`(Last Updated: 2025-10-09) | `fc00::/7` Unique-Local: Source・Destination・Forwardable が True、Globally Reachable が `False [4]`、Reserved-by-Protocol が False。25 行の一覧で、`fd00:ec2::254`・`fd20:ce::254`・`fd00:c1::a9fe:a9fe` を含む行は `fc00::/7` だけ | 設計書の「どれも `fc00::/7` の中」と一致 | 確認済み(公式) |

### 論点 3: AWS `fd00:ec2::253`・`fd00:ec2::123`

| アドレス | 出典(URL・場所) | 原文の引用 | 結論 | 確度 |
|---|---|---|---|---|
| `fd00:ec2::253` | AWS VPC User Guide「Understanding Amazon DNS」`https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html` の「Amazon DNS server」節 | 「The Route 53 Resolver is located at `169.254.169.253` (IPv4), `fd00:ec2::253` (IPv6), and at the primary private IPV4 CIDR range provisioned to your VPC plus two.」 | Route 53 Resolver(Amazon DNS サーバ)。DNS 用でメタデータではない。同節に「You cannot filter traffic to or from the Amazon DNS server using network ACLs or security groups.」(「Rules and considerations」) | 確認済み(公式。本文が返った) |
| `fd00:ec2::123` | AWS EC2 User Guide「Set the time reference on your EC2 instance to use the local Amazon Time Sync Service」`https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-ec2-ntp.html` の冒頭と「Access the IPv6 endpoint of the Amazon Time Sync Service」節 | 「IPv6: `fd00:ec2::123` (Only accessible on Nitro-based instances.)」。「The IPv6 endpoint is only accessible on Nitro-based instances.」 | Amazon Time Sync Service の NTP。メタデータではない | 確認済み(公式。本文が返った) |
| `fd00:ec2::254`(参考) | AWS EC2 User Guide「Access instance metadata for an EC2 instance」`https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instancedata-data-retrieval.html` の「IPv6 support」と「Metadata」タブ | 「ensure that you enable and use the IPv6 address of the IMDS `[fd00:ec2::254]` instead of the IPv4 address `169.254.169.254`」「These IP addresses are link-local addresses and are valid only from the instance.」 | IMDS の IPv6 アドレス。設計書と一致 | 確認済み(公式) |
| 「Link-local addresses」の節 | AWS EC2 User Guide「Amazon EC2 instance IP addressing」`https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html` の「Link-local addresses」 | 「Link-local address ranges: IPv4 – 169.254.0.0/16 ... IPv6 – fe80::/10」。サービスの列挙は IPv4 のみ: IMDS `169.254.169.254`、Route 53 Resolver `169.254.169.253`、Time Sync `169.254.169.123`、AWS KMS servers | この節には `fd00:ec2::` のアドレスは載っていない(取得した範囲では確認できなかった)。IPv6 の 3 つは、上の 3 つの個別ページに書かれている | 確認済み(公式) |

- 共有の制限(参考): 3 つのページに「There is a 1024 packet per second (PPS) limit to services that use link-local addresses.」の記述がある(IMDS・DNS・NTP・Windows ライセンスの合算)。
- 検索結果の要約には、「`fd00:ec2::/32` は AWS 用に予約済みでルートを足せない」とあったが、これは検索要約のみで、原文は開いていない。未確認。

### 論点 4: WHATWG URL Standard の `\`

出典: `https://url.spec.whatwg.org/` 「4.4 Basic URL parser」(本文を 2 回に分けて取得)と、`https://raw.githubusercontent.com/whatwg/url/main/url.bs`。

| 箇所 | 原文の引用(短い断片) | `\` の扱い |
|---|---|---|
| special scheme の定義 | 「A special scheme is an ASCII string that is listed in the first column of the following table.」表: `ftp`(21)・`file`(null)・`http`(80)・`https`(443)・`ws`(80)・`wss`(443) | 前回未確認だった表の中身を、原文で確認 |
| scheme state → special authority slashes state | 「Otherwise, if url is special, set state to special authority slashes state.」 | スキーム直後。`//` でなくても次へ進む(下) |
| special authority slashes state | 「set state to special authority ignore slashes state and decrease pointer by 1.」(`//` でない場合) | `\` を要求しないが、拒否もしない |
| special authority ignore slashes state | 「If c is neither U+002F (/) nor U+005C (\), then set state to authority state and decrease pointer by 1.」 | `\` は `/` と同じ。連続するものを読み飛ばす |
| authority state | 「c is the EOF code point, U+002F (/), U+003F (?), or U+0023 (#)」または「url is special and c is U+005C (\)」の分岐。その中で「If atSignSeen is true and buffer is the empty string, host-missing validation error, return failure.」、そうでなければ host state へ | `\` は authority の終端 |
| host state / hostname state | 同じ「url is special and c is U+005C (\)」で終端し、path start state へ | `\` はホストの終端 |
| relative state | 「Otherwise, if url is special and c is U+005C (\), invalid-reverse-solidus validation error」(relative slash state へ) | `\` は `/` と同じ(相対参照) |
| relative slash state | 「If url is special and c is U+002F (/) or U+005C (\), then:」、その中に「If c is U+005C (\), invalid-reverse-solidus validation error.」 | 同上 |
| path start state | special のとき「if c is U+005C (\), invalid-reverse-solidus validation error」を出し、path state へ。`?` は query state、`#` は fragment state へ | 同上 |
| path state | 第 1 条件「c is EOF or "/", or url is special and c is U+005C (\), or (no state override and c is "?" or "#")」。中に「If url is special and c is U+005C (\), invalid-reverse-solidus validation error.」。`?` は query state、`#` は fragment state へ | `\` は区切り。`?`・`#` に達した時点で path は終わり、以降は別の state |
| query state | 第 1 手順「If encoding is not UTF-8 and ...」、第 2 手順「If (no state override and c is "#") or c is EOF」で buffer を符号化して query に足す。第 3 手順「if c is not a URL code point and not "%", flag an invalid-URL-unit validation error」のあと「append c to buffer」 | **`\` は手順に現れない**(2 経路で一致)。URL code point でないので validation error(通知のみ)が出るが、`/` には変換されない |
| fragment state | 「If c is not EOF: ... UTF-8 percent-encode c using the fragment percent-encode set and append it to fragment.」 | **`\` は手順に現れない**(2 経路で一致) |

validation error の定義(原文): 「invalid-reverse-solidus: The URL has a special scheme and it uses U+005C (\) instead of U+002F (/).」「invalid-URL-unit: A code point is found that is not a URL unit.」

**クエリの `\` の符号化(前回の未確認項目)**: 同じページの percent-encode set の定義(原文の断片):
- 「query percent-encode set」: 「consisting of the C0 control percent-encode set and U+0020 SPACE, U+0022 ("), U+0023 (#), U+003C (<), and U+003E (>).」
- 「special-query percent-encode set」: 「consisting of the query percent-encode set and U+0027 (').」
- 「C0 control percent-encode set」: 「consisting of C0 controls and all code points greater than U+007E (~).」
- 「fragment percent-encode set」: C0 control の集合に、U+0020、`"`、`<`、`>`、`` ` `` を加えたもの。

どの集合にも `\`(U+005C)は入っていない。したがって WHATWG は、クエリ(とフラグメント)の `\` を `%5C` に変えず、そのまま残す(解釈: 集合の定義と、query state が buffer をその集合で符号化する手順からの導出。取得ツールも同じ結論を返した)。

設計書 CW-K-28 との照合: 設計書 5.2 規則 1 の後段「最初の `?` または `#` より前の部分にある `\` を `/` に置き換える。`?`・`#` より後の `\` は `/` に置き換えない」は、WHATWG の path state・host・authority の挙動と一致する。`http://a.example\@b.example/` の例(ホスト `a.example`)も、authority state の「url is special and c is U+005C (\)」で終端するので、原文と一致する。確度: 確認済み(公式。2 経路で一致。手順の全文を目視したのではなく、断片の引用と要約による)。

## 設計書との食い違い(書き換えの提案。設計書は書き換えていない)

- **D1(4.2 の `192.0.0.0/24` の記述。`connector-web-v0.4.md` L261 付近と 18.4 の CW-U-30 の行)**: 設計書は「Forwardable・Globally Reachable が False(例外は `192.0.0.9/32`・`192.0.0.10/32` の Anycast)」と書く。原文では、`/24` の行は Source・Destination・Forwardable・Globally Reachable・Reserved-by-Protocol のすべてが False だが、同じレジストリに `192.0.0.0/29`(Forwardable が True、Globally Reachable は False)、`192.0.0.8/32`(Source が True)、`192.0.0.170/32, 192.0.0.171/32`(Reserved-by-Protocol が True)の行があり、`.9`・`.10` だけが例外ではない。提案する書き方: 「`/24` の行は Forwardable・Globally Reachable とも False。内側の行で、`192.0.0.0/29`(IPv4 Service Continuity Prefix)は Forwardable が True、`.9`・`.10`(PCP・TURN の Anycast)は Forwardable・Globally Reachable とも True」。また、同じ項の「社内サイトがこの範囲を使うことはない(導出: 経路に流れないアドレス)」の根拠は、`/29` と `.9`・`.10` が Forwardable のため、このままでは正確でない。「これらは、ホスト名でサイトを公開する用途ではないプロトコル用の割り当て(RFC 7335・7723・8155 など)で、社内サイトが使うことはない(推測)」のように言い換えるのが安全。`/24` 全体を拒否する結論は変わらない。
- **D2(5.2 L325 と 18.4 の CW-U-30 の行・「残る未確認」)**: 「WHATWG がクエリの `\` をパーセント符号化するかは未確認」は、**符号化しない**と確定できる(query percent-encode set に `\` が無い)。書き直しの提案: 「WHATWG はクエリの `\` を符号化しない(そのまま残す)。クエリの `\` を `%5C` にするのは、`external_id` の衝突(I-12)を避けるための本書の独自の規則で、WHATWG の挙動とは異なる。サーバが `%5C` を `\` として復号するのが通常(推測)なので、受け取る値は同じ見込み」。「残る未確認」の「WHATWG がクエリの `\` をパーセント符号化するか」は削れる。設計の結論(規則 7)は変わらない。
- **D3(4.2 L266 と 18.4 の CW-U-30 の行・CW-K-29)**: 「AWS の `fd00:ec2::253`(DNS)・`fd00:ec2::123`(時刻)は、公式の記述を確認できていない(未確認)」は、確認済みに更新できる。`::253` は Route 53 Resolver(VPC User Guide「Understanding Amazon DNS」)、`::123` は Amazon Time Sync Service(EC2 User Guide。Nitro ベースのみ)。「メタデータではなく秘密を返さない見込み」は、用途が DNS・NTP と確認できたので、推測から事実に近づく(ただし「秘密を返さない」は公式の記述ではなく、解釈)。加えない判断自体は、そのまま成り立つ(判断はユーザー・設計側。調査者の推奨ではない)。「残る未確認」から AWS の 2 つを削れる。
- **D4(軽微。18.4 の CW-U-30 の行)**: 「IANA の表の列の値(要約の再構成)」は、HTML と CSV の 2 経路で確認できたので、「残る未確認」から削れる。`urlsplit` の実行結果(Python の挙動)は、今回も範囲外で、未確認のまま。

食い違いが無かった点(設計書の記述が原文と一致): 4.2 の `168.63.129.16/32` の説明(ポート 80・32526、DNS、ロードバランサのヘルス、DHCP、全リージョン)、GCP `fd20:ce::254` と OCI `fd00:c1::a9fe:a9fe` の「IPv6 のみ」、`fd00:ec2::254`(AWS IMDS)、`192.0.0.192` が Oracle の旧 Compute Classic のメタデータであること、IANA の `192.0.0.0/24` の Forwardable・Globally Reachable が False であること、WHATWG の `\` の適用範囲。

## 出典

| 情報 | URL | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|
| IANA IPv4 Special-Purpose Address Registry(HTML) | https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml | Last Updated 2026-12-08 | 公式 | 開いて確認(表の値が返った。取得ツールの要約を経由) |
| IANA IPv4 Special-Purpose Address Registry(CSV) | https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry-1.csv | 同上 | 公式 | 開いて確認(5 行が返った。ヘッダ行と `.170/.171` の行は引用長の制限で返らず) |
| IANA IPv6 Special-Purpose Address Registry | https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml | Last Updated 2025-10-09 | 公式 | 開いて確認(要約経由) |
| Azure `168.63.129.16` | https://learn.microsoft.com/en-us/azure/virtual-network/what-is-ip-address-168-63-129-16 | 2026-03-12 | 公式 | 開いて確認(本文が返った) |
| GCP「View and query VM metadata」 | https://docs.cloud.google.com/compute/docs/metadata/querying-metadata | 更新日の表示なし | 公式 | 開いて確認(要約経由) |
| Oracle OCI「Getting Instance Metadata」 | https://docs.oracle.com/iaas/Content/Compute/Tasks/gettingmetadata.htm | 不明 | 公式 | 開いて確認(要約経由) |
| Oracle Compute Classic「Retrieving Instance Metadata」 | https://docs.oracle.com/en/cloud/iaas/compute-iaas-cloud/stcsg/retrieving-instance-metadata.html | 不明 | 公式 | 開いて確認(要約経由) |
| AWS VPC「Understanding Amazon DNS」 | https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html | 不明 | 公式 | 開いて確認(本文が返った) |
| AWS EC2「Set the time reference ... Amazon Time Sync Service」 | https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-ec2-ntp.html | 不明(例の出力は 2026-05) | 公式 | 開いて確認(本文が返った) |
| AWS EC2「Access instance metadata for an EC2 instance」 | https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instancedata-data-retrieval.html | 不明 | 公式 | 開いて確認(本文が返った) |
| AWS EC2「Amazon EC2 instance IP addressing」(Link-local addresses) | https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html | 不明 | 公式 | 開いて確認(本文が返った) |
| WHATWG URL Standard | https://url.spec.whatwg.org/ | Living Standard | 公式 | 開いて確認(全文 190743 文字を offset 0 と 100000 の 2 回で取得。要約経由) |
| WHATWG URL Standard のソース | https://raw.githubusercontent.com/whatwg/url/main/url.bs | main | 公式 | 開いて確認(offset 80000 の 1 回。query・fragment・path state。要約経由) |

## 見つからなかったもの・取れなかったもの

- AWS の `fd00:ec2::/32`(または `fd00::/16`)が AWS の予約範囲であることの原文: 今回は開いていない(検索結果の要約のみ。設計書 4.2 が引く AWS 白書の「Amazon reserved range」の記述も、今回は再確認していない)。
- WHATWG の手順は、断片の引用と要約であり、HTML のソースを 1 文字ずつ目視していない。実装前に、必要なら `https://url.spec.whatwg.org/#query-state` などのアンカーを人が直接見るとより確実。
- IANA の CSV のヘッダ行と `192.0.0.170/32, 192.0.0.171/32` の行は、取得ツールの制限で原文を引用できなかった(HTML の表で値は確認済み)。
- Python の `urlsplit`・`ipaddress` の実際の挙動(`\` の分解、`168.63.129.16` の `is_private`・`is_global`)は、今回も範囲外。実装時の単体テストで確かめる(設計書 18.4 の方針どおり)。
- 現行 OCI のページに `192.0.0.192` が無いこと: 取得ツールの回答(「appear anywhere in the page」ではない)に基づく否定の確認で、ページ全文を目視していない。

## 確度と不確かな点

- 確認済み(公式の原文。複数経路): IANA `192.0.0.0/24` ほかの行の値(HTML と CSV)、WHATWG の query・fragment に `\` が無いこと(`url.spec.whatwg.org` と `url.bs`)、クエリの percent-encode set に `\` が無いこと。
- 確認済み(公式。単一経路で足りる性質の事実): Azure・GCP・OCI・AWS のアドレスと用途、IANA IPv6 の `fc00::/7`。
- 解釈(調査者の判断): 「クエリの `\` は WHATWG では符号化されない」は、集合の定義と手順からの導出(取得ツールも同じ結論)。D1〜D4 の書き換え案は提案で、設計の判断はユーザー・設計側。
- すべての `WebFetch` は別モデルによる要約を経由している。引用は取得結果に含まれていた断片であり、手順の全文の転載ではない。
- 依頼者が判断すること: D1〜D4 を設計書(v0.4)に反映するか。AWS の `fd00:ec2::253`・`::123` を固定の拒否に加えるか(用途は DNS・NTP と確認できた。加える・加えないは設計判断)。
