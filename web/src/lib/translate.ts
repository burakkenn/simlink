/** Turkish is the source text and the key; i18n/en.json holds the English (see docs/…-dil-destegi-design.md). */
export type Lang = 'tr' | 'en';
export type Params = Record<string, string | number>;
type Catalogue = Record<string, Record<string, string>>;

const HOLE = /\{([*@#~]?)([^{}]+)\}/g;
const CONTEXT = / @@.*$/;
const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** {name} is replaced by its value; {name|one|many} picks the English word for that count. */
export const fill = (text: string, params: Params = {}): string =>
  text.replace(HOLE, (all, _kind, hole: string) => {
    const [name, one, many] = hole.split('|');
    if (!(name in params)) return all;
    return one === undefined ? String(params[name]) : String(params[name]) === '1' ? one : many;
  });

interface Pattern { re: RegExp; holes: { kind: string; name: string }[]; en: string; size: number }

export class Translator {
  readonly entries = new Map<string, string>();
  private patterns: Pattern[] = [];
  private cache = new Map<string, string>();

  constructor(catalogue: Catalogue) {
    for (const section of Object.values(catalogue)) {
      for (const [k, v] of Object.entries(section)) this.entries.set(k, v);
    }
    for (const [key, en] of this.entries) {
      if (!key.includes('{') || CONTEXT.test(key)) continue;
      const holes: Pattern['holes'] = [];
      let source = '', last = 0;
      for (const m of key.matchAll(HOLE)) {
        source += esc(key.slice(last, m.index)) + (m[1] === '#' ? '(\\d\\S*?)' : '(.+?)');
        holes.push({ kind: m[1], name: m[2] });
        last = m.index! + m[0].length;
      }
      source += esc(key.slice(last));
      this.patterns.push({ re: new RegExp(`^${source}$`, 's'), holes, en, size: key.replace(HOLE, '').length });
    }
    // a sentence that carries another one is opened first; then the most specific wins
    const carries = (p: Pattern) => Number(p.holes.some((h) => h.kind === '*'));
    this.patterns.sort((a, b) => carries(b) - carries(a) || b.size - a.size);
  }

  /** The app's own text; `params` fill the {holes}. */
  t(lang: Lang, key: string, params?: Params): string {
    return fill(lang === 'en' ? this.entries.get(key) ?? key.replace(CONTEXT, '') : key.replace(CONTEXT, ''), params);
  }

  /** A finished Turkish sentence (server message, old run): found by exact text, then by sentence pattern. */
  tr(lang: Lang, text: string): string {
    if (lang !== 'en' || !text) return text;
    const hit = this.entries.get(text) ?? this.cache.get(text);
    if (hit !== undefined) return hit;
    let out = text;
    for (const p of this.patterns) {
      const m = p.re.exec(text);
      if (!m) continue;
      const params: Params = {};
      p.holes.forEach((h, i) => {
        const v = m[i + 1];
        params[h.name] = h.kind === '*' ? this.tr(lang, v) : h.kind === '@' ? this.column(lang, v)
          : h.kind === '~' ? v.replace(',', '.') : v; // messages carry Turkish decimal commas
      });
      out = fill(p.en, params);
      break;
    }
    if (this.cache.size > 2000) this.cache.clear();
    this.cache.set(text, out);
    return out;
  }

  /** A column name belongs to the user's file; only the automatic "Sütun 3" is ours to translate. */
  column(lang: Lang, name: string): string {
    return /^Sütun \d/.test(name) ? this.tr(lang, name) : name;
  }
}

/** **bold** and `mono` of a translated sentence as safe HTML. */
export const rich = (s: string): string =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`(.+?)`/g, '<span class="mono">$1</span>');
