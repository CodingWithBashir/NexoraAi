/**
 * Tiny, dependency-free Markdown → HTML renderer for assistant output and reports.
 * Escapes all input first, so v-html is safe for model-generated text.
 * Supports: headings, paragraphs, bold/italic, inline code, fenced code (highlighted),
 * ordered/unordered lists, tables, blockquotes and [n] citation pills.
 */
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

const KW: Record<string, string[]> = {
  python: 'def return import from as if elif else for while in try except finally raise with class lambda yield not and or is None True False pass break continue async await print self'.split(' '),
  js: 'const let var function return import from export default if else for while in of new class extends async await try catch finally throw typeof null undefined true false this'.split(' '),
  bash: 'cd ls echo export sudo npm pip python git cat mkdir rm if then fi for do done'.split(' '),
}

export function highlight(code: string, lang = 'python'): string {
  const l = lang === 'ts' || lang === 'typescript' || lang === 'javascript' || lang === 'vue' ? 'js' : lang === 'sh' || lang === 'shell' ? 'bash' : lang
  const kws = new Set(KW[l] ?? KW.python)
  const re = /(#[^\n]*|\/\/[^\n]*)|("""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)(?=\s*\()|([A-Za-z_][A-Za-z0-9_]*)|(@[A-Za-z_.]+)/g
  let out = ''
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(code))) {
    out += esc(code.slice(last, m.index))
    const [tok, com, str, num, fn, word, deco] = m
    if (com && !(l === 'js' && com.startsWith('#'))) out += `<span class="tk-c">${esc(tok)}</span>`
    else if (str) out += `<span class="tk-s">${esc(tok)}</span>`
    else if (num) out += `<span class="tk-n">${esc(tok)}</span>`
    else if (fn) out += kws.has(fn) ? `<span class="tk-k">${esc(fn)}</span>` : `<span class="tk-f">${esc(fn)}</span>`
    else if (word) out += kws.has(word) ? `<span class="tk-k">${esc(word)}</span>` : esc(word)
    else if (deco) out += `<span class="tk-f">${esc(deco)}</span>`
    else out += esc(tok)
    last = m.index + tok.length
  }
  out += esc(code.slice(last))
  return out
}

function inline(s: string): string {
  let h = esc(s)
  h = h.replace(/`([^`]+)`/g, '<code>$1</code>')
  h = h.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  h = h.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>')
  h = h.replace(/\[(\d{1,2})\]/g, '<span class="cite" data-cite="$1">$1</span>')
  return h
}

export function renderMarkdown(src: string, opts: { streaming?: boolean } = {}): string {
  const lines = src.replace(/\r/g, '').split('\n')
  const out: string[] = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    // fenced code
    const fence = line.match(/^```(\w*)/)
    if (fence) {
      const lang = fence[1] || 'text'
      const buf: string[] = []
      i++
      while (i < lines.length && !lines[i].startsWith('```')) buf.push(lines[i++])
      i++
      const code = buf.join('\n')
      out.push(
        `<div class="code-block"><div class="code-head"><span>${esc(lang)}</span><button class="code-copy" data-copy>Copy</button></div><pre><code>${highlight(code, lang)}</code></pre></div>`,
      )
      continue
    }
    if (/^#{1,3}\s/.test(line)) {
      const lvl = line.match(/^#+/)![0].length
      out.push(`<h${lvl}>${inline(line.replace(/^#+\s/, ''))}</h${lvl}>`)
      i++
      continue
    }
    if (line.startsWith('|') && lines[i + 1]?.match(/^\|[\s:|-]+\|$/)) {
      const cells = (l: string) => l.replace(/^\||\|$/g, '').split('|').map((c) => c.trim())
      const head = cells(line)
      i += 2
      const rows: string[][] = []
      while (i < lines.length && lines[i].startsWith('|')) rows.push(cells(lines[i++]))
      out.push(
        `<table><thead><tr>${head.map((h) => `<th>${inline(h)}</th>`).join('')}</tr></thead><tbody>${rows
          .map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`)
          .join('')}</tbody></table>`,
      )
      continue
    }
    if (/^>\s?/.test(line)) {
      const buf: string[] = []
      while (i < lines.length && /^>\s?/.test(lines[i])) buf.push(lines[i++].replace(/^>\s?/, ''))
      out.push(`<blockquote>${inline(buf.join(' '))}</blockquote>`)
      continue
    }
    if (/^\s*[-*]\s/.test(line)) {
      const buf: string[] = []
      while (i < lines.length && /^\s*[-*]\s/.test(lines[i])) buf.push(lines[i++].replace(/^\s*[-*]\s/, ''))
      out.push(`<ul>${buf.map((b) => `<li>${inline(b)}</li>`).join('')}</ul>`)
      continue
    }
    if (/^\s*\d+\.\s/.test(line)) {
      const buf: string[] = []
      while (i < lines.length && /^\s*\d+\.\s/.test(lines[i])) buf.push(lines[i++].replace(/^\s*\d+\.\s/, ''))
      out.push(`<ol>${buf.map((b) => `<li>${inline(b)}</li>`).join('')}</ol>`)
      continue
    }
    if (!line.trim()) {
      i++
      continue
    }
    const buf: string[] = []
    while (i < lines.length && lines[i].trim() && !/^(#{1,3}\s|```|\||>|\s*[-*]\s|\s*\d+\.\s)/.test(lines[i])) buf.push(lines[i++])
    out.push(`<p>${inline(buf.join(' '))}</p>`)
  }
  let html = out.join('')
  if (opts.streaming) {
    const caret = '<span class="stream-caret"></span>'
    html = /<\/(p|li|h\d|td)>(<\/(ul|ol|tr|tbody|table)>)*$/.test(html) ? html.replace(/<\/(p|li|h\d|td)>((<\/(ul|ol|tr|tbody|table)>)*)$/, `${caret}</$1>$2`) : html + caret
  }
  return html
}
