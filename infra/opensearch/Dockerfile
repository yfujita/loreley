# 検索インデックス(schema/search-index.json)の日本語アナライザに必要な、kuromoji と ICU のプラグインを
# 入れた OpenSearch。本体とプラグインの版は一致が必要で、名前を指定した導入は本体と同じ版を取得するので、
# 版は OPENSEARCH_VERSION の 1 か所で決まる。ビルドには artifacts.opensearch.org への接続が要る。
ARG OPENSEARCH_VERSION=3.9.0
FROM opensearchproject/opensearch:${OPENSEARCH_VERSION}
RUN /usr/share/opensearch/bin/opensearch-plugin install --batch analysis-kuromoji analysis-icu
