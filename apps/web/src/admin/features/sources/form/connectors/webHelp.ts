// `web` の取得設定に添える固定の説明(sources v0.4 2.3.1・2.3.5)。

export const WEB_NOTICE = {
  lead: '公開されていて、ログインが不要な Web サイトだけが対象です',
  body: '(認証や Cookie は設定できません)。サイトの robots.txt に従い、間隔(既定 1 秒)をあけて取得します。localhost や社内の特別なアドレスには接続できません。詳しい制約は、下の「運用上の注意」を確認してください。',
} as const

/** 「範囲の決まり方と例」(開閉式。Web Connector 設計書 4.1)。 */
export const SCOPE_HELP = {
  rule: '「巡回する範囲」を空にしたときは、各起点の URL の「ディレクトリ」にあたる部分から始まる URL が対象になります。起点の URL を 1 つずつ見て決まります。',
  examples: [
    {
      startUrl: 'https://wiki.example/docs/index.html',
      prefix: 'https://wiki.example/docs/',
      note: null,
    },
    { startUrl: 'https://wiki.example/docs/', prefix: 'https://wiki.example/docs/', note: null },
    { startUrl: 'https://wiki.example/docs', prefix: 'https://wiki.example/docs/', note: null },
    { startUrl: 'https://wiki.example/docs?x=1', prefix: 'https://wiki.example/docs/', note: null },
    { startUrl: 'https://wiki.example/', prefix: 'https://wiki.example/', note: null },
    {
      startUrl: 'https://wiki.example/docs/v1.2',
      prefix: 'https://wiki.example/docs/',
      note: '「.」を含む最後の部分はファイル名として扱う',
    },
    {
      startUrl: 'https://wiki.example/wiki/Main_Page',
      prefix: 'https://wiki.example/wiki/Main_Page/',
      note: '拡張子のない最後の部分はディレクトリとして扱う',
    },
  ],
  warning:
    '/wiki/Main_Page のように拡張子のないページを起点にすると、範囲は /wiki/Main_Page/ 以下だけになり、同じ階層の別ページ(/wiki/Other_Page)は入りません。',
  workaround:
    '同じ階層も対象にするときは、「巡回する範囲」に https://wiki.example/wiki/ と書きます。',
  replacement:
    '「巡回する範囲」に 1 件以上書くと、この自動の範囲の代わりにそれが使われます(足されません)。',
  startUrlInScope: '起点の URL は、指定した範囲に入っていなければ保存できません。',
} as const

/** 「運用上の注意(登録前に確認)」の 8 項目(WU-P-7)。 */
export const OPERATION_NOTES: readonly { title: string; detail: string }[] = [
  {
    title: 'ログインが必要なページは取得できません',
    detail:
      '認証・Cookie・ヘッダーは設定できません。範囲内のページがログイン画面へ転送されたり、アクセスを拒否(401・403)されると、そのページを飛ばし、ジョブの警告に出します。起点の URL のときは、クロールが失敗します。ログイン画面の URL を「ログイン画面の URL」に書くと、原因が分かりやすくなります。',
  },
  {
    title: 'エラーになるページは、飛ばして続けます',
    detail:
      '範囲の外への転送、リダイレクトのループ、401・403・423・425、サーバーエラー(500 番台)、接続・タイムアウトの失敗などが該当します。飛ばしたページと、そこからしか辿れないページのうち、以前に取り込んだ文書は、期限(TTL)を過ぎると削除されることがあります。起点の URL でエラーになったときと、エラーが続いて上限(既定 20 件)に達したときは、クロールが失敗します。毎回エラーになるページは、ジョブの警告に出る URL を参考に、「除外する URL」に追加してください。',
  },
  {
    title: 'ページが静かに外れることがあります',
    detail:
      'サイト(WAF など)が一時的に 400・405 などの 4xx を返したページは、エラーにならずに列挙から外れ、そのページと、そこからしか辿れないページは、期限(TTL)を過ぎると削除されることがあります。起点の URL で返ったときは、クロールが失敗します。',
  },
  {
    title: '認証値を含む URL は取得しません',
    detail:
      'token・password・signature などの名前のクエリを含む URL は範囲外にし、ジョブの警告に件数を出します。key・auth は除いていません。?key=<API キー> のような URL は範囲内になり、索引やジョブの記録に残りうるので、そのような URL が多いサイトは対象にしないでください。',
  },
  {
    title: 'セッション ID は URL から取り除かれます',
    detail:
      'sid・session・jsessionid などの名前のパラメータは、別のページを指す意味で使われていても取り除かれ、異なるページが 1 件にまとまることがあります。',
  },
  {
    title: 'URL の同一視は限られます',
    detail:
      'スキーム・ホストの大文字小文字や既定のポートなどは揃えますが、/docs と /docs/、クエリの順序が違う URL は、別の文書として登録されます(転送されていれば 1 件になります)。',
  },
  {
    title: '接続できないアドレスがあります',
    detail:
      'localhost・ループバック・リンクローカル、100.64.0.0/10(共有アドレス空間。社内サイトで使われることがある)、クラウドのメタデータのアドレスなど、固定で拒否するアドレスがあります。加えて、運用の設定(Crawler 側)で拒否するネットワークがあります。社内サイトに接続できない場合は、管理者に確認してください。',
  },
  {
    title: '文字コードは、ページが宣言していないと文字化けすることがあります',
    detail: '宣言のない EUC-JP などは、既知の制約です。',
  },
]
