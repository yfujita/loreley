// LLM の回答(非信頼)を、描いてよい要素だけの木にする(CF 5.1・CFE 6 章)。HTML の文字列は作らない。
// 木の型にない要素(画像・リンク・生の HTML)は描く手段がないので、文字だけを残す。
import MarkdownIt, { type Token } from 'markdown-it'

import { CITATION_MARKER_PATTERN, splitByCitationMarkers, type TextSegment } from './citations'

export type ElementTag =
  | 'p'
  | 'h3'
  | 'h4'
  | 'h5'
  | 'h6'
  | 'strong'
  | 'em'
  | 'ul'
  | 'ol'
  | 'li'
  | 'blockquote'
  | 'table'
  | 'thead'
  | 'tbody'
  | 'tr'
  | 'th'
  | 'td'

export type MarkdownNode =
  | TextSegment
  | { type: 'break' }
  | { type: 'rule' }
  | { type: 'code'; children: TextSegment[] }
  | { type: 'codeBlock'; children: TextSegment[] }
  | { type: 'element'; tag: ElementTag; children: MarkdownNode[]; start?: number }

const parser = new MarkdownIt({ html: false, linkify: false, typographer: false })
// `[出典1]: …` の行がリンクの定義とみなされて消えないようにする(印と形が同じ)。
parser.disable('reference')
// `[出典1](…)` がリンクの文字とみなされると、角括弧が消えて印と分からなくなる(`citations` にない番号も
// 文字で残る)。リンクより先に、印の形を文字として確定する。
const MARKER_AT_POSITION = new RegExp(CITATION_MARKER_PATTERN, 'y')
parser.inline.ruler.before('link', 'citation_marker', (state, silent) => {
  // `silent` はリンクの文字の範囲を探すときの読み飛ばし。ここで印をまとめて飛ばすと、角括弧の
  // 入れ子とみなされて、印を含むリンク(`[詳細[出典1]](…)`)が解析されなくなる。
  if (silent) return false
  MARKER_AT_POSITION.lastIndex = state.pos
  const match = MARKER_AT_POSITION.exec(state.src)
  if (match === null) return false
  state.pending += match[0]
  state.pos += match[0].length
  return true
})

const ELEMENT_TAGS: ReadonlySet<string> = new Set<ElementTag>([
  'p',
  'strong',
  'em',
  'ul',
  'ol',
  'li',
  'blockquote',
  'table',
  'thead',
  'tbody',
  'tr',
  'th',
  'td',
])

/** 見出しは、質問の `h2` より下の階層にする(CV 4.3)。 */
function toElementTag(token: Token): ElementTag | null {
  if (token.type === 'heading_open') {
    const level = Math.min(Number(token.tag.slice(1)) + 2, 6)
    return `h${level}` as ElementTag
  }
  return ELEMENT_TAGS.has(token.tag) ? (token.tag as ElementTag) : null
}

/** 開きと閉じの対になったトークンの列を、入れ子の木にする。 */
function toNodes(tokens: Token[], citedNumbers: ReadonlySet<number>): MarkdownNode[] {
  const root: MarkdownNode[] = []
  // 開いている要素の子の列。対応を決めていない要素は、親の列をそのまま積んで、中身だけを残す。
  const stack: MarkdownNode[][] = [root]
  // 印は、分かれたトークンにまたがらないように、続く文字をまとめてから探す。
  let pendingText = ''
  const append = (...nodes: MarkdownNode[]) => stack[stack.length - 1]!.push(...nodes)
  const flushText = () => {
    append(...splitByCitationMarkers(pendingText, citedNumbers))
    pendingText = ''
  }
  const appendCode = (type: 'code' | 'codeBlock', content: string) => {
    flushText()
    append({ type, children: splitByCitationMarkers(content, citedNumbers) })
  }
  // リンクは「文字(URL)」の文字にする。開いたリンクの URL と、文字の始まりを覚える。
  let link: { url: string; textStart: number } | null = null

  const visit = (token: Token) => {
    switch (token.type) {
      case 'inline':
        for (const child of token.children ?? []) visit(child)
        flushText()
        return
      case 'softbreak':
        pendingText += '\n'
        return
      case 'hardbreak':
        flushText()
        append({ type: 'break' })
        return
      case 'hr':
        append({ type: 'rule' })
        return
      case 'code_inline':
        appendCode('code', token.content)
        return
      case 'code_block':
      case 'fence':
        appendCode('codeBlock', token.content)
        return
      case 'link_open': {
        const url = parser.normalizeLinkText(String(token.attrGet('href') ?? ''))
        link = { url, textStart: pendingText.length }
        return
      }
      case 'link_close': {
        // 文字が URL そのもの(`<https://…>`)なら 1 回だけ出す。
        if (link !== null && pendingText.slice(link.textStart) !== link.url) {
          pendingText += `(${link.url})`
        }
        link = null
        return
      }
      case 'image':
        // 読み込むだけで外部への通信が起きうるので、代替テキストだけを出す。
        pendingText += token.content
        return
    }
    // tight なリストの段落は `hidden`(要素にしない)。
    if (token.hidden) return
    if (token.nesting === 0) {
      pendingText += token.content
      return
    }
    flushText()
    if (token.nesting === -1) {
      stack.pop()
      return
    }
    const tag = toElementTag(token)
    if (tag === null) {
      stack.push(stack[stack.length - 1]!)
      return
    }
    const element: MarkdownNode = { type: 'element', tag, children: [] }
    const start = token.attrGet('start')
    if (tag === 'ol' && start !== null) element.start = Number(start)
    append(element)
    stack.push(element.children)
  }

  for (const token of tokens) visit(token)
  flushText()
  return root
}

/** `citedNumbers` にある番号の印だけを印の節にする。`done` の前は空にして、すべての印を除く。 */
export function parseAnswer(text: string, citedNumbers: ReadonlySet<number>): MarkdownNode[] {
  return toNodes(parser.parse(text, {}), citedNumbers)
}
