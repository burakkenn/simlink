import catalogue from '../../../i18n/en.json';
import { Translator, type Lang, type Params } from './translate';

export type { Lang } from './translate';
export { rich } from './translate';

const translator = new Translator(catalogue);
const state = $state<{ lang: Lang }>({ lang: 'tr' });

export const lang = (): Lang => state.lang;
/** The app's own text, in the language of the screen. */
export const t = (key: string, params?: Params): string => translator.t(state.lang, key, params);
/** A finished Turkish sentence from the server. */
export const tr = (text: string): string => translator.tr(state.lang, text);
export const column = (name: string): string => translator.column(state.lang, name);

/** Only the language on screen; nothing is recalculated and no input changes. */
export function showLang(l: Lang): void {
  state.lang = l;
  if (typeof document !== 'undefined') document.documentElement.lang = l;
}

export async function setLang(l: Lang): Promise<void> {
  showLang(l);
  try {
    await fetch('/api/settings', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ lang: l }),
    });
  } catch {
    /* not saved, but valid for this session */
  }
}
