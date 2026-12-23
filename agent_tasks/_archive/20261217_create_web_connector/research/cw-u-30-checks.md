# CW-U-30 外部事実の確認: SSRF 拒否範囲のクラウド特別アドレスと、WHATWG URL の `\` の扱い

- 調査日: 2026-12-18
- このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。
- 依頼の要旨: (1) `168.63.129.16`・`192.0.0.192` がクラウド用の特別なアドレスか、主要クラウドのメタデータ・アドレスに設計書の固定拒否の漏れがないか。(2) WHATWG URL Standard で special scheme の `\` を `/` として扱う規則の適用範囲(ホスト・パスだけか、クエリ・フラグメントは変換されないか)と、Python `urllib.parse` との差。
- 対象バージョン: WHATWG URL Standard は Living Standard(2026-12-18 時点の `main`、`url.bs` の長さ 166856 文字)。Python は CPython `main` の `Lib/urllib/parse.py` と 3.x 公式ドキュメント(3.12 の変更記述を含む)。クラウドの文書は 2026-12 時点の公式ページ。Bash が使えないため、Python は実行せず、ソースの記述だけで確認した。
- 注意: `WebFetch` は別モデルによる要約を返す。以下の引用は、その回答に含まれた原文の抜粋。

## 結論

1. `168.63.129.16` は Azure 公式で「virtual public IP address」と説明される特別なアドレス(WireServer・DNS・LB ヘルスプローブ・DHCP)。IANA の特別用途レジストリには載っていない通常の公開アドレス空間なので、プライベート判定・グローバル判定では弾けない。設計書の固定拒否に個別に足す価値がある(解釈)。
2. `192.0.0.192` は Oracle の旧 Compute Classic の文書にメタデータ用として載っている(`http://192.0.0.192/{version}/metadata`)。IANA では `192.0.0.0/24`(IETF Protocol Assignments)に含まれ、個別の行はない。`192.0.0.0/24` は Forwardable・Globally Reachable ともに False(例外は `192.0.0.9/32`・`192.0.0.10/32`)。現行の OCI IMDS は `169.254.169.254` と `fd00:c1::a9fe:a9fe` で、`192.0.0.192` の記載はない。
3. 既存の固定拒否で漏れる可能性が高いのは IPv6 側。GCP の `fd20:ce::254` と OCI の IPv6-only 用 `fd00:c1::a9fe:a9fe` は、`fd00:ec2::254` だけの個別拒否では防げず、`fc00::/7`(ULA)を許可する設計だと通る(解釈)。IPv4 側は、AWS・GCP・DO・Azure(IMDS)・OCI が `169.254.169.254`、Alibaba の `100.100.100.200` が `100.64.0.0/10` に含まれるため、既存の拒否で足りる。
4. WHATWG URL では、`\` を `/` と同じに扱うのは special URL のスキーム直後の区切り・ホスト終端・パス区切りだけ。query state と fragment state の手順に U+005C は一度も現れず、`\` は変換されない。
5. Python `urllib.parse` は `\` を区切りとして扱わない(netloc の終端は `/` `?` `#` だけ)。`http://a.example\@b.example/` のような入力で、WHATWG の解釈(ホストは `a.example`)と Python の解釈(`\` はホストの一部)が食い違う。

止めた理由: 全論点について、公式の原文(または原文を返す要約)で根拠が得られた。未確認の項目は下に残した。

## 論点ごとの根拠

| # | 論点 | 答え | 根拠(URL・場所・短い引用) | 確度 |
|---|---|---|---|---|
| 1 | `168.63.129.16` は特別なアドレスか | Azure が所有する「virtual public IP address」。VM Agent の Ready 通知、DNS、LB ヘルスプローブ、DHCP、PaaS ロールの heartbeat に使う。全リージョン・全ソブリンクラウドで共通で変わらない。VM のホストノードの仮想 IP。`http://168.63.129.16/?comp=versions` に GET で応答がある(WireServer。ポート 80 と 32526)。 | Microsoft Learn「Azure IP Address 168.63.129.16 Overview」(updated_at 2026-03-12)冒頭「is a virtual public IP address that facilitates communication channels to Azure platform resources」、「Scope」節「Microsoft owns this special public IP address and it doesn't change」「The virtual machine Agent requires outbound communication over ports 80/tcp and 32526/tcp with WireServer (168.63.129.16)」 | 確認済み(公式。要約経由) |
| 2 | `168.63.129.16` は IANA の特別用途に載るか | 載らない(通常の公開アドレス空間)。Python の `is_private`・`is_global` 系の判定では弾けない可能性が高い。 | IANA IPv4 Special-Purpose Address Registry の要約回答「168.63.129.16 \| Not listed in the registry」。「弾けない」は解釈(Python は実行していない)。 | 確認済み(登録なし。要約経由)/ 解釈(判定ヘルパーの挙動) |
| 3 | `192.0.0.192` は Oracle のメタデータか | 旧 Oracle Compute Cloud(パンくず「Using Oracle Cloud Infrastructure Compute Classic」)の文書にある。 | Oracle「Retrieving Instance Metadata」: `http://192.0.0.192/{version}/metadata`、`http://192.0.0.192/latest/user-data`。Cloud at Customer の文書も同アドレスの例(検索結果の要約。ページは未取得)。当該ページに「legacy/deprecated」の注記は無かった。 | 確認済み(公式) |
| 4 | 現行の OCI IMDS のアドレス | `169.254.169.254`(IPv4・デュアルスタック)と `fd00:c1::a9fe:a9fe`(IPv6-only VNIC)。`192.0.0.192` は載っていない。 | Oracle「Getting Instance Metadata」: 「HTTP endpoint listening on 169.254.169.254 for IPv4 and dual stack VNICs while listening on fd00:c1::a9fe:a9fe on IPv6-only VNICs」 | 確認済み(公式。要約経由) |
| 5 | `192.0.0.0/24` の IANA での位置づけ | 「IETF Protocol Assignments」。Source・Destination・Forwardable・Globally Reachable のすべて False。脚注 [2]「Not useable unless by virtue of a more specific reservation」。例外: `192.0.0.9/32`(PCP Anycast)・`192.0.0.10/32`(TURN Anycast)は全て True。`192.0.0.170/32`・`192.0.0.171/32`(NAT64/DNS64 Discovery)は全て False。`192.0.0.192` の個別行は無い。 | IANA IPv4 Special-Purpose Address Registry の要約回答の表(上記のとおり)。 | 確認済み(公式。要約経由。表の列は要約の再構成なので、実装前に原文表の再確認が望ましい) |
| 6 | 主要クラウドのメタデータ・アドレス | 下の「補足 A」の表。IPv4 は `169.254.169.254`(AWS・GCP・Azure IMDS・DO・OCI)と `100.100.100.200`(Alibaba)が中心。IPv6 は AWS `fd00:ec2::254`、GCP `fd20:ce::254`、OCI `fd00:c1::a9fe:a9fe`。 | 補足 A の各出典。 | 確認済み(公式。AWS の `fd00:ec2::253`・`::123` は未確認) |
| 7 | WHATWG: `\` を `/` 扱いにする箇所 | special URL に限り、(a) scheme の後の `//` を読み飛ばす special authority ignore slashes state、(b) authority state・host state の終端、(c) relative state / relative slash state、(d) path start state、(e) path state の区切り、(f) file 系の state。special URL でなければ(非 special)`\` は普通の文字。 | WHATWG URL Standard「4.4 Basic URL parser」。special authority ignore slashes state:「If c is neither U+002F (/) nor U+005C (\), then set state to authority state and decrease pointer by 1.」path state の第 1 条件:「url is special and c is U+005C (\)」。path start state:「If c is U+005C (\), invalid-reverse-solidus validation error.」relative state:「Otherwise, if url is special and c is U+005C (\), invalid-reverse-solidus validation error」。authority state・host state:「url is special and c is U+005C (\)」で終端。 | 確認済み(公式。`url.spec.whatwg.org` と `url.bs` の 2 経路。要約経由) |
| 8 | WHATWG: クエリ・フラグメント内の `\` | 変換されない。query state・fragment state の手順に U+005C は現れない。`\` が来ても、URL code point でない文字として invalid-URL-unit の validation error(通知のみ)になるだけで、`/` には変わらない。 | `url.bs` の query state・fragment state について「U+005C does not appear in any of its steps」(要約の回答)。query state 第 1 手順「If encoding is not UTF-8 and one of the following is true:」、fragment state 第 1 手順「If c is not the EOF code point, then:」を引用して確認。もう一方の取得(`url.spec.whatwg.org`)でも同じ内容。 | 確認済み(公式。2 経路で一致。「手順に現れない」は要約の判断なので、`url.bs` の該当節を目視できると更に確実) |
| 9 | 区切りの先後の関係 | path state で `?` か `#` に達するまでが path。`\` を `/` として扱うのは、その手前まで。`?` 以降は query state、`#` 以降は fragment state に入るため、`\` の変換規則は及ばない。 | path state の第 1 条件「c is U+003F (?) or U+0023 (#)」(state override が無いとき)と、手順「If c is "?", set url's query to the empty string and state to query state」「If c is "#", ... fragment state」(要約の再構成)。 | 確認済み(公式。要約経由) |
| 10 | Python `urllib.parse` との差 | `urlsplit` は `\` を一切扱わない。netloc の終端は `/` `?` `#` だけ。WHATWG に合わせているのは、先頭の C0 制御・空白の除去(3.12〜)と、タブ・改行の除去(3.10〜)のみ。公式文書は「cannot be claimed compliant with either」と明記。 | CPython `Lib/urllib/parse.py`(main)の `_splitnetloc`:`for c in '/?#':`。バックスラッシュは `urlsplit`・`urlparse` で扱われない(要約の回答)。Python 3.x 文書「urllib.parse」: 「These functions incorporate some aspects of both, but cannot be claimed compliant with either.」「Changed in version 3.10: ASCII newline and tab characters are stripped from the URL.」「Changed in version 3.12: Leading WHATWG C0 control and space characters are stripped from the URL.」 | 確認済み(公式。ソースの要約)。Python を実行した検証は未実施 |

## 補足

### A. 主要クラウドのメタデータ・アドレス(公式の記述)

| クラウド | アドレス | 出典の記述(短い引用) | 設計書の既存拒否で覆われるか(解釈) |
|---|---|---|---|
| AWS | `169.254.169.254`、`[fd00:ec2::254]` | AWS EC2 User Guide「Access instance metadata for an EC2 instance」: 「http://169.254.169.254/latest/meta-data/」「http://[fd00:ec2::254]/latest/meta-data/」「link-local addresses and are valid only from the instance」 | IPv4 は 169.254.0.0/16 で覆われる。IPv6 は `fd00:ec2::254` を個別に拒否する予定。 |
| AWS(周辺) | DNS `169.254.169.253`、時刻 `169.254.169.123`。IPv6 側 `fd00:ec2::253`・`fd00:ec2::123` | IPv4 側は検索結果の要約で確認(公式ページは `...instancedata-data-retrieval` の「Packets per second」にリンクローカルのサービスとして DNS・IMDS・NTP の記載あり)。IPv6 側の `::253`・`::123` は、取得できた公式ページ(What's New)に記載が無く、未確認。 | IPv4 は覆われる。IPv6 の `fd00:ec2::253`・`::123` は未確認なので拒否に入れるかは任意。 |
| AWS(周辺) | AWS が `fd00::/16` を予約 | AWS 白書「Supporting Amazon VPC services」: 「Valid IPv6 ULA space is anything under fd00::/8 that does not overlap with the Amazon reserved range fd00::/16」 | `fd00:ec2::254` と `fd00:c1::a9fe:a9fe` はどちらも `fd00::/16` 内。この範囲全体の拒否は、一般的な ULA の利用を妨げにくいという見方ができる(解釈)。 |
| GCP | `metadata.google.internal`、`169.254.169.254`、`fd20:ce::254`(IPv6-only インスタンス用) | Google Cloud「View and query VM metadata」「Metadata server endpoints」: 「http://metadata.google.internal/computeMetadata/v1」「http://169.254.169.254/computeMetadata/v1」「http://fd20:ce::254/computeMetadata/v1」 | IPv4 は覆われる。`fd20:ce::254` は、ULA を許可する設計だと漏れる(`fd00:ec2::254` だけでは足りない)。 |
| Azure | `169.254.169.254`(IMDS)、`168.63.129.16`(WireServer・DNS・ヘルスプローブ・DHCP) | Microsoft Learn「Azure Instance Metadata Service」(updated_at 2026-05-04): 「a well-known, non-routable IP address (169.254.169.254). You can only access it from within the VM.」。`168.63.129.16` は論点 1。 | `169.254.169.254` は覆われる。`168.63.129.16` は漏れる(IANA 登録なしの公開アドレス空間)。 |
| Oracle(現行 OCI) | `169.254.169.254`、`fd00:c1::a9fe:a9fe` | 論点 4。 | IPv4 は覆われる。IPv6 の `fd00:c1::a9fe:a9fe` は、ULA を許可する設計だと漏れる。 |
| Oracle(旧 Compute Classic) | `192.0.0.192` | 論点 3。 | `192.0.0.0/24` の全体を拒否する(IANA で Globally Reachable が False、例外は `.9`・`.10`)か、個別に拒否すれば覆える。 |
| Alibaba | `100.100.100.200` | Alibaba Cloud「Get instance properties from within an ECS instance by using the metadata service」: 「100.100.100.200 is a link-local address reachable only from within an ECS instance over its virtual network interface」 | `100.64.0.0/10`(100.64.0.0〜100.127.255.255)に含まれ、覆われる。 |
| DigitalOcean | `169.254.169.254` | DigitalOcean「How to Access Information about a Droplet using the Metadata API」: 「special, static, link-local IP address 169.254.169.254」 | 覆われる。IPv6 の記載は見つからなかった。 |
| 参考(AWS ECS・EKS) | `169.254.170.2`・`169.254.170.23` | 既存の調査 `ssrf-prevention.md`(OWASP の要約経由)に記載。今回は原文で未確認。 | 169.254.0.0/16 で覆われる。 |

IANA の `100.64.0.0/10`「Shared Address Space」は Forwardable True・Globally Reachable False、`169.254.0.0/16`「Link Local」は Forwardable False・Globally Reachable False(要約経由)。

### B. 設計への含意(解釈。調査者の意見)

- 追加を検討する個別拒否: `168.63.129.16/32`、`192.0.0.0/24`(または少なくとも `192.0.0.192/32`)、IPv6 の `fd20:ce::254/128`・`fd00:c1::a9fe:a9fe/128`(`fd00:ec2::254` と並べる)。
- IPv6 ULA の個別拒否は、全クラウドの IPv6 アドレスを網羅することになるため、将来の追加に弱い。IPv6 の ULA を社内サイトで許可する必要が無いなら、`fc00::/7` を一括で拒否する選択肢もある(依頼の範囲外)。
- `\` の扱い: SSRF の検証側(Python の `urlsplit` と `ipaddress`)と、実際に接続するクライアント(httpx など)の URL 解釈が食い違うと、検証の迂回になりうる。検証で使った分解結果をそのまま接続に使う、または `\` を含む URL を範囲外にする(special scheme の URL の authority・path に `\` があれば拒否)、のどちらかで食い違いを避けられる。ここで挙げた接続側ライブラリの挙動は今回の調査では確認していない。

## 出典

| 情報 | URL | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|
| WHATWG URL Standard(Basic URL parser、special scheme の定義、各 state) | https://url.spec.whatwg.org/ | Living Standard | 公式 | 開いて確認(要約経由。全文 190743 文字を 2 回に分けて取得) |
| WHATWG URL Standard のソース(`url.bs`) | https://raw.githubusercontent.com/whatwg/url/main/url.bs | main | 公式 | 開いて確認(要約経由。path・query・fragment・path start・special authority ignore slashes の各節) |
| IANA IPv4 Special-Purpose Address Registry | https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml | 取得時点 | 公式 | 開いて確認(要約経由。表の再構成) |
| Azure `168.63.129.16` | https://learn.microsoft.com/en-us/azure/virtual-network/what-is-ip-address-168-63-129-16 | 2026-03-12 | 公式 | 開いて確認(本文が返った) |
| Azure IMDS | https://learn.microsoft.com/en-us/azure/virtual-machines/instance-metadata-service | 2026-05-04 | 公式 | 開いて確認(冒頭の記述のみ確認) |
| Oracle Compute Classic「Retrieving Instance Metadata」(`192.0.0.192`) | https://docs.oracle.com/en/cloud/iaas/compute-iaas-cloud/stcsg/retrieving-instance-metadata.html | 不明 | 公式 | 開いて確認(要約経由) |
| Oracle OCI「Getting Instance Metadata」 | https://docs.oracle.com/iaas/Content/Compute/Tasks/gettingmetadata.htm | 不明 | 公式 | 開いて確認(要約経由) |
| AWS EC2「Access instance metadata for an EC2 instance」 | https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instancedata-data-retrieval.html | 不明 | 公式 | 開いて確認(本文が返った) |
| AWS 白書「Supporting Amazon VPC services」(ULA・`fd00::/16` の予約) | https://docs.aws.amazon.com/whitepapers/latest/ipv6-on-aws/supporting-amazon-vpc-services.html | 不明 | 公式 | 開いて確認(本文が返った。ただし返った内容は VPC の IP アドレス指定の章で、依頼の `fd00:ec2::253`・`::123` の記載は無かった) |
| AWS What's New「IPv6 endpoints for EC2 IMDS・Time Sync・VPC DNS」 | https://aws.amazon.com/about-aws/whats-new/2021/08/Ipv6-amazon-ec2-metadata-time-sync-vpc-dns | 2021-08-25 | 公式 | 開いて確認(アドレスの記載なし) |
| GCP「View and query VM metadata」 | https://docs.cloud.google.com/compute/docs/metadata/querying-metadata | 不明 | 公式 | 開いて確認(要約経由) |
| Alibaba「Get instance properties ... by using the metadata service」 | https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/ | 不明 | 公式 | 開いて確認(要約経由) |
| DigitalOcean「Access Information about a Droplet using the Metadata API」 | https://docs.digitalocean.com/products/droplets/how-to/access-metadata/ | 不明 | 公式 | 開いて確認(要約経由) |
| CPython `Lib/urllib/parse.py` | https://raw.githubusercontent.com/python/cpython/main/Lib/urllib/parse.py | main | 公式 | 開いて確認(要約経由) |
| Python 公式「urllib.parse」 | https://docs.python.org/3/library/urllib.parse.html | 3.x(3.12 の記述を含む) | 公式 | 開いて確認(要約経由) |
| CPython bpo-40338(`\` をホストに含む URL の報告)・bpo-35748 | https://bugs.python.org/issue40338 、https://bugs.python.org/issue35748 | 2020・2019 | 一次(Issue) | 未確認(検索結果の要約のみ) |

## 見つからなかったもの・取れなかったもの

- AWS の `fd00:ec2::253`(DNS)・`fd00:ec2::123`(時刻)は、公式ページで確認できなかった(What's New にアドレスが無く、白書のページは別の章が返った)。EC2 User Guide の「Link-local addresses」(`using-instance-addressing`)や VPC DNS の文書を探せば確認できる見込み。
- Azure の IMDS を IPv6 で受ける場合のアドレスは探していない。DigitalOcean と Alibaba は、取得したページに IPv6 のメタデータ・アドレスの記載が無かった(存在しないとは断定しない)。
- Oracle の `192.0.0.192` の廃止時期や、Cloud at Customer の文書(要約のみ)は未確認。
- CPython の bpo-40338・bpo-35748 の本文は開いていない(検索結果の要約のみ)。Python の `urlsplit` が実際に `\` をどう分解するかの実行確認(例: `urlsplit("http://a.example\\@b.example/")`)は、Bash が無く未実施。
- WHATWG の special scheme の一覧(`ftp`・`file`・`http`・`https`・`ws`・`wss`)は、定義の引用(「listed in the first column of the following table」)までで、表の中身は今回の要約で確認していない(既知の事実としては記憶に頼るため、使うなら原文確認が必要)。
- クエリのパーセントエンコード集合に `\` が含まれるか(つまり、`\` が `%5C` に変わるか、そのまま残るか)は未確認。手順に `\` が現れないので `/` に変換されないことは確かだが、符号化の有無は別の確認が要る。

## 確度と不確かな点

- 確認済み(公式):`168.63.129.16` の位置づけ、Oracle 旧文書の `192.0.0.192`、各クラウドの IMDS アドレス(AWS・GCP・Azure・OCI・Alibaba・DO)、IANA の `192.0.0.0/24` の扱い、Python の `_splitnetloc` の区切り、WHATWG の `\` の適用箇所(2 経路で一致)。
- 複数経路で裏取り:WHATWG の query state・fragment state に `\` が無いこと(`url.spec.whatwg.org` と `url.bs`)。
- 要約経由であること:すべての WebFetch は別モデルの要約を経由している。IANA の表と WHATWG の各 state の引用は、実装・設計書に転記する前に原文で再確認するのが望ましい。
- 解釈:「拒否に足すべき」「ULA の一括拒否」「検証と接続の URL 解釈の食い違い」は調査者の判断で、公式の推奨ではない。
- 依頼者が判断すること:`168.63.129.16`・`192.0.0.0/24`・IPv6 の `fd20:ce::254`・`fd00:c1::a9fe:a9fe` を固定拒否に足すか。足す場合の範囲(個別か、`192.0.0.0/24`・`fd00::/16` のような広い範囲か)。
