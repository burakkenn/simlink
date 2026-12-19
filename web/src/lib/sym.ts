/**
 * How result and size names are shown: kt_net -> K with "t,net" set small below (i18n/symbols.json,
 * shared with the report). results.csv keeps the short names.
 */
import table from '../../../i18n/symbols.json';
import { t } from './i18n.svelte';

type Sym = [string, string, string];
const MAP = new Map(Object.entries(table).filter(([k]) => k !== '_') as [string, Sym][]);
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const RE = new RegExp(`(?<![\\p{L}\\p{N}_])(${[...MAP.keys()].sort((a, b) => b.length - a.length)
  .map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})(?![\\p{L}\\p{N}_])`, 'gu');

const word = (s: string) => {
  const core = s.trim();
  return core ? s.replace(core, t(core)) : s;
};

function shown(key: string): string {
  const [base, sub, after] = MAP.get(key)!;
  return esc(word(base)) + (sub ? `<sub>${esc(word(sub))}</sub>` : '') + esc(word(after));
}

/** Plain text in, HTML out: names get their small letters. */
export function symHtml(text: string): string {
  return esc(text).replace(RE, (m) => shown(m));
}

/** HTML in (e.g. from rich()), HTML out; tags are left alone. */
export function symInHtml(html: string): string {
  return html.split(/(<[^>]*>)/).map((part) => (part.startsWith('<') ? part : part.replace(RE, (m) => shown(m)))).join('');
}
