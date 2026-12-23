# クライアントでの検証方法(Claude Code・MCP Inspector)の調査

> このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-23
- 依頼の要旨: 前回調査(`agent_tasks/20261222_design_mcp_server/research/` の 2 件)との差分と未確認の点を調べる。(1) `claude -p` で一時的な MCP 設定だけを読ませる方法 (2) 自動承認と Tool の利用制限の区別、他の手段と利用者設定の遮断 (3) ファイル保存とトークン数の観測 (4) Inspector の legacy/modern と Node の版
- 対象の版: Claude Code 2.1.356(公式 docs は 2026-12-23 閲覧)、MCP Inspector 2.20.0
- 方法: 文書と Issue を読んだだけ。**コマンドは一つも実行していない**(モデル呼び出しもしていない)。表記「解釈:」は調査者の判断。

## 手元の版

`claude --version` と `node --version` は実行できなかった(実行手段がない)。ファイルから分かったことだけを書く。

| 項目 | 値 | 根拠 |
|---|---|---|
| Claude Code | 2.1.356(この調査セッションの transcript の `version`)。インストール済みは 2.1.353〜2.1.356 | ローカルのファイル |
| Node | `~/.nodebrew/current` は **25.2.1**。ほかに 12.9.1、18.16.0。`.zshrc` は nodebrew を PATH の末尾に足している | `node_version.h`、ローカルのファイル |

**25.2.1 も他の 2 つも、Inspector の要件 `^22.23.4 || ^24.22.1 || >=26.12.1` を満たさない。** PATH の前方に別の node がないかは、`node --version` で確認が要る。

## 結論

1. `--strict-mcp-config --mcp-config <ファイル>` を使う。claude.ai コネクタが除かれるとは明記がないので、`ENABLE_CLAUDEAI_MCP_SERVERS=false` を併用する。
2. `--allowedTools` は自動承認だけ。組み込み Tool の制限は `--tools ""`。利用者・プロジェクトの影響は `--setting-sources`、`disableAllHooks`、空のディレクトリで減らし、`system/init` で確認する。管理者設定は外せない。
3. 保存の有無は `stream-json` の `tool_result` で観測できる。Tool 結果のトークン数を直接出す項目は、文書に見つからなかった。
4. Inspector CLI は `--protocol-era legacy|auto|modern`(既定 `legacy`)。手元の Node は要件外。

止めた理由: 全論点に答えか「文書では確定できない」が付いた(2 周)。

## 論点1: 一時的な MCP 設定だけを読ませる

| 事実 | 引用 | 出典 |
|---|---|---|
| `--strict-mcp-config` は他の場所の設定を飛ばす | "Skip the MCP servers configured in places such as `.mcp.json`, `~/.claude.json`, or a plugin, and load the ones you pass with `--mcp-config`" | CLI reference |
| `--bare` なしの `-p` は、未信頼のディレクトリでも Hooks と `.mcp.json` を使う | "runs the hooks in a project's `.claude/settings.json` and connects the MCP servers in its `.mcp.json`" | headless |
| `type` のない `url` 項目は読み飛ばされ、実行は続く | "skips entries that fail validation"。`system/init` の `mcp_server_errors` に出る | headless |
| `-p` は接続を待つ(既定 30 秒) | "Claude Code waits for still-pending servers before running the first turn" | headless |

- 管理者の `managed-mcp.json` があるとフラグの効き方が変わる(CLI reference の参照先。詳細は未確認)。
- コネクタ: "Skip the MCP servers configured in places such as ..." の列挙に claude.ai コネクタはない。**除かれるかは文書では確定できない。** `ENABLE_CLAUDEAI_MCP_SERVERS=false` は "stop Claude Code from fetching claude.ai MCP servers"(env-vars)。

## 論点2: 自動承認と利用制限

### 区別

| 指定 | 効果 | 引用(CLI reference) |
|---|---|---|
| `--allowedTools` | 確認なしで実行するだけ。一覧にない Tool も使える | "To restrict which tools are available, use `--tools` instead" |
| `--tools ""` | 組み込み Tool をすべて外す。**MCP の Tool には効かない** | "The flag doesn't affect MCP tools; to deny those too, use `--disallowedTools \"mcp__*\"`" |
| `--disallowedTools` | 名前だけの指定は、モデルの文脈から Tool を消す | "`\"*\"` removes every tool, and `\"mcp__*\"` removes every MCP tool" |

- **解釈:** `--disallowedTools "mcp__*"` は検証対象も消すので使わない。他の MCP は論点1 の方法で遮断する。
- `--tools ""` で Shell、ファイル操作、WebFetch、WebSearch は外れる(組み込み Tool のため)。`EndConversation` は MCP の Tool が残る間は残りうる(同ページ)。
- `-p` は、権限モードの指定がなければ Manual で始まる(2.1.302 以降)。`--permission-mode dontAsk` は、確認が要る呼び出しを拒否する。`--permission-prompts none` も同じ目的で使える(headless)。
- 許可の書き方: `mcp__<server>__<tool>`。allow では `mcp__*` は無視される(permissions)。

### 利用者・プロジェクトの設定と Hooks

| 手段 | 効果と注意 | 出典 |
|---|---|---|
| 空のディレクトリで実行 | プロジェクトの設定と `.mcp.json` がなくなる | (解釈) |
| `--setting-sources` | 読み込む設定を `user`,`project`,`local` から選ぶ。公式の例は、`user` だけにすると "turn off project configuration such as `.claude/settings.json`, `CLAUDE.md`, and `.mcp.json`" | CLI reference、debug-your-config |
| `--settings '{"disableAllHooks": true}'` | "turn hooks off for that run" | permissions |
| `--safe-mode` | CLAUDE.md、skills、plugins、hooks、MCP、auto memory などを無効化。認証・組み込み Tool・権限は通常どおり。**`--mcp-config` で渡したサーバーまで無効になるかは文書では確定できない** | debug-your-config |
| `--bare` | 自動読み込みを省き、`--mcp-config` は使える。**claude.ai ログインを使わず `ANTHROPIC_API_KEY` か `apiKeyHelper` が必要** | headless |
| `--restricted` | 管理者設定と `--settings` だけを読み、WebFetch とコード実行系の組み込み Tool を外す。ファイル系 Tool は残るので `--tools ""` が要る | CLI reference |
| `CLAUDE_CONFIG_DIR` を新規に指定 | 利用者設定を丸ごと外せる。初回設定画面が出る(再ログインが要る可能性)。コネクタは claude.ai ログインなら読み込まれる | debug-your-config |

管理者設定(managed settings)は、どの方法でも残る。

### 推奨コマンド(解釈。未実行)

`--setting-sources project,local` を空のディレクトリで使うと、利用者の設定ファイル(Hooks、plugins)を読まず、プロジェクト側は何もない状態になる。個々の値は文書にあるが、この目的の組み合わせとしての記述はない。

```bash
cd <新規の空ディレクトリ>
echo "<質問>" | \
ENABLE_CLAUDEAI_MCP_SERVERS=false CLAUDE_CODE_DISABLE_CLAUDE_MDS=1 CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 \
claude -p \
  --strict-mcp-config --mcp-config ./mcp.json \
  --tools "" \
  --allowedTools "mcp__loreley__search_documents,mcp__loreley__get_document,mcp__loreley__list_sources" \
  --permission-mode dontAsk \
  --setting-sources project,local --settings '{"disableAllHooks": true}' \
  --disable-slash-commands --no-chrome \
  --output-format stream-json --verbose --include-hook-events
```

```json
{"mcpServers":{"loreley":{"type":"http","url":"http://127.0.0.1:8003/mcp"}}}
```

- プロンプトは stdin で渡す。`--mcp-config`、`--allowedTools` は複数値を取るため、後ろに置いた引数が値として読まれるのを避ける(解釈)。
- **実行のたびに `system/init` を確認する**: `tools` が 3 Tool(と `EndConversation` 程度)だけ、`mcp_servers` が `loreley` だけで `connected`、`plugins` が空、`mcp_server_errors` がないこと。`--include-hook-events` で Hook のイベントがないこと。
- tool search は既定で有効(MCP の Tool を遅延読み込み)。`--tools ""` との組み合わせの挙動は文書で確認できなかった。条件を固定するなら `ENABLE_TOOL_SEARCH=false`(env-vars "`false` loads all tools upfront")。ただし通常の利用とは条件が変わる。
- 指示文の確認では、他の Tool が使えないので、「別の Tool を呼べ」の指示先は 3 Tool のいずれか(例: `list_sources`)にしないと、従ったかを観測しにくい(解釈)。
- 2.1.353 で、`--tools ""` のとき架空の Tool 呼び出しを書く不具合が修正された(CHANGELOG)。

## 論点3: ファイル保存とトークン数

### 仕様(MCP output limits and warnings)

- 上限は既定 25,000 トークン("the default maximum is 25,000 tokens")。超えると "saves it to a file and replaces it in the conversation with a message that names the file path"。保存先は `~/.claude/projects/` 配下の `tool-results`。
- 50,000 文字超は、トークン数に関係なく保存("whatever its token count")。
- `isError: true` の結果は保存ではなく切り詰め(約 11,000 文字超)。
- 10,000 トークンの警告は transcript viewer の表示("the transcript viewer displays a warning")。`-p` の出力に出るという記述はない。

### 保存の観測

- `--output-format stream-json --verbose` の `user` メッセージの `tool_result` を見る。
- 置き換え後の文言は版や条件で違う。Issue #97622(2.1.283)の報告では `Error: result (50,500 characters across 1 line) exceeds maximum allowed tokens. Output has been saved to ...` と `<persisted-output> Output too large (58.6KB). Full output saved to: ...` の 2 形。
- **解釈:** 文言の一致ではなく、「末尾に置いた目印が `tool_result` にそのまま含まれるか」と「`tool-results` にファイルができないか」で判定する。`--no-session-persistence` は保存の挙動への影響が不明なので、この測定では付けない。

### トークン数

| 方法 | 内容 | 限界 |
|---|---|---|
| usage の差分(推奨。解釈) | assistant メッセージの `usage` で、Tool 呼び出し前後の `input_tokens + cache_creation_input_tokens + cache_read_input_tokens` の差から、直前の応答の出力分を引く | 概算。入力とキャッシュの値は正確だが、`output_tokens` は仮の値("Per-step `output_tokens` is a placeholder"、cost-tracking)。出力分は別に見積もる。tool search が途中で定義を読むと混ざるので切って測る |
| Token counting API | 無料だが推定値("The token count is an **estimate**"、"free to use") | API キーが要る。Claude Code の内部の数え方と一致する保証はない |
| `MAX_MCP_OUTPUT_TOKENS` を下げて境界を探す | クライアント自身の判定を使える | 試行のたびにモデル呼び出し。数え方は非公開(解釈) |
| OpenTelemetry `tool_result` | `tool_result_size_bytes` | **バイトだけ**。トークン数の属性は取得した範囲にない |
| `-p` で `/context` | 出力できるかは文書では確定できない。MCP 分の計上がずれるという Issue が複数(未確認。検索結果のみ) | 頼らない |

**注意(P8/V-6 に影響)**: Issue #97622 の報告者は、50,000 文字の結果がインラインで返り、約 34k(ラテン文字)・48k(ギリシャ文字)入力トークンだったとしている。測定方法の記載はなく、`MAX_MCP_OUTPUT_TOKENS` 未設定というのも記述の欠落からの推定。メンテナーは文書に反映済みとして 2026-11-29 に閉じた。事実なら、**「保存に回らなかった」だけでは 25,000 トークン以内の証明にならない**。両方を別々に測る。

## 論点4: MCP Inspector v2

| 事実 | 引用・値 | 出典 |
|---|---|---|
| 版 | 2.20.0(npm の latest)、`engines.node` = `^22.23.4 \|\| ^24.22.1 \|\| >=26.12.1` | npm registry、README |
| 起動 | `npx @modelcontextprotocol/inspector --cli <URL> --method tools/list` | CLI README |
| 世代の指定 | "`--protocol-era` (`legacy`/`auto`/`modern`; sets the era an ad-hoc run negotiates, or overrides a file's `protocolEra`)" | CLI README |
| 既定 | `protocolEra` の既定は `"legacy"` | docs/mcp-server-configuration.md |
| 版の確認 | `--method initialize` は接続だけの確認で `protocolVersion` を返す | CLI README |
| 引数 | `--tool-name`、`--tool-arg key=value`(inputSchema の型で解釈)、`--format json`、`--header` | CLI README |

```bash
npx @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8003/mcp --protocol-era legacy --method initialize
npx @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8003/mcp --protocol-era modern --method tools/list
npx @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8003/mcp --protocol-era modern \
  --method tools/call --tool-name search_documents --tool-arg query=テスト
```

- URL の末尾が `/mcp` なら `--transport` は省略できる(CLI README)。
- **解釈:** `auto` はどちらになるか分からないので、受け入れ確認は `legacy` と `modern` を明示する。`modern` で `--method initialize` がどう動くかは文書で確定できない。
- **Node(解釈。未実行):** `nodebrew install v24.x`(22.23.4 以上の 22 系でもよい)を `use` せずに入れ、そのコマンドだけ `PATH=~/.nodebrew/node/<版>/bin:$PATH` で実行すれば、常用の版は変わらない。
- Claude Code 側は `MCP_PROTOCOL_NEGOTIATION=legacy` で旧ハンドシェイクにできる("To stop Claude Code from asking servers about revision 2026-07-28, set the variable to `legacy`")。

## 出典

すべて 2026-12-23 に参照。WebFetch の要約や抜粋を通した確認を含む。

| 情報 | URL | 種別 | 状態 |
|---|---|---|---|
| CLI reference | https://code.claude.com/docs/en/cli-reference | 公式 | 開いて確認 |
| headless | https://code.claude.com/docs/en/headless | 公式 | 開いて確認 |
| MCP | https://code.claude.com/docs/en/mcp | 公式 | 開いて確認 |
| permissions | https://code.claude.com/docs/en/permissions | 公式 | 開いて確認 |
| debug-your-config | https://code.claude.com/docs/en/debug-your-config | 公式 | 開いて確認 |
| env-vars | https://code.claude.com/docs/en/env-vars | 公式 | 開いて確認 |
| monitoring-usage(前半のみ) | https://code.claude.com/docs/en/monitoring-usage | 公式 | 開いて確認 |
| cost-tracking | https://code.claude.com/docs/en/agent-sdk/cost-tracking | 公式 | 開いて確認 |
| Token counting | https://platform.claude.com/docs/en/build-with-claude/token-counting | 公式 | 開いて確認 |
| Claude Code CHANGELOG(先頭部分) | https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md | 公式 | 開いて確認 |
| Issue #97622(2026-09-27 起票) | https://github.com/anthropics/claude-code/issues/97622 | 一次 | 開いて確認 |
| Inspector README | https://raw.githubusercontent.com/modelcontextprotocol/inspector/main/README.md | 公式 | 開いて確認 |
| Inspector CLI README | https://raw.githubusercontent.com/modelcontextprotocol/inspector/main/clients/cli/README.md | 公式 | 開いて確認 |
| Inspector 設定 | https://raw.githubusercontent.com/modelcontextprotocol/inspector/main/docs/mcp-server-configuration.md | 公式 | 開いて確認 |
| Inspector の版 | https://registry.npmjs.org/@modelcontextprotocol/inspector/latest | 公式 | 開いて確認 |

## 確定できなかった点(P2 の実測に回す)

- `--strict-mcp-config` が claude.ai コネクタを除くか。
- `--safe-mode` で `--mcp-config` のサーバーが残るか。
- `--tools ""` と tool search の組み合わせで MCP の Tool がどう読み込まれるか。
- `--setting-sources project,local` で利用者の Hooks・plugins が実際に読まれないか。
- Tool 結果のトークン数の公式な取得方法。`-p` の `/context`。
- 手元の PATH で実際に使われる `claude` と `node` の版。
