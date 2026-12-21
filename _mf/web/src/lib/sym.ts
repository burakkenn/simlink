/** Names with small letters below the line on screen: Rp0,2 -> R with "p0,2" small, εp -> ε with "p" small. */
const RE = /(?<![\p{L}\p{N}_])(Rp0[,.]2|εp)(?![\p{L}\p{N}_])/gu;
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const shown = (m: string) => (m === 'εp' ? 'ε<sub>p</sub>' : `R<sub>${m.slice(1)}</sub>`);

/** Plain text in, HTML out. */
export function symHtml(text: string): string {
  return esc(text).replace(RE, shown);
}

/** HTML in (e.g. from rich()), HTML out; tags are left alone. */
export function symInHtml(html: string): string {
  return html.split(/(<[^>]*>)/).map((p) => (p.startsWith('<') ? p : p.replace(RE, shown))).join('');
}
