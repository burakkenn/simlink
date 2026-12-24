/** Yardımcı on the page: the account, the talk, and the proposal under an answer. */
import { ApiError } from '../lib/api';
import { t, tr } from '../lib/i18n.svelte';
import { app } from '../lib/store.svelte';
import { part } from '../part/store.svelte';
import * as api from './api';
import { cardOf, type Card } from './cards';
import { pieces, plain, screenNow, type Piece } from './facts';

/** shown: how many of its signs are written so far */
export interface Turn { who: 'me' | 'ai'; text: string; said: Piece[][]; shown: number; card: Card | null; asks: string[]; error: string | null; ready: boolean }
const POLL_MS = 1000, WRITE_MS = 1100, STEP_MS = 30, TALK = 8;
const message = (e: unknown): string => tr(e instanceof Error ? e.message : String(e));

export class Helper {
  open = $state(false);
  page = $state<'talk' | 'settings'>('talk');
  ai = $state.raw<api.AiState | null>(null);
  /** Claude Code on this computer; null: not asked yet */
  claude = $state.raw<{ found: boolean; signed: boolean } | null>(null);
  turns = $state<Turn[]>([]);
  busy = $state(false);
  /** what went wrong with a setting or with signing in */
  error = $state<string | null>(null);
  #stop: AbortController | null = null;
  #poll: ReturnType<typeof setTimeout> | null = null;

  /** the account that answers is ready */
  get able(): boolean { return !!this.ai && (this.ai.who === 'claude' ? this.claude?.signed !== false : this.ai.chatgpt.signed); }
  readonly starts = $derived.by((): string[] => {
    if (app.step === 'mat') return [t('Bu ekranda ne yapıyorum?'), t('Akma gerilmesi ne demek?')];
    if (part.bay !== 'own') return app.view === 'result' ? [t('Bu sonuç ne demek?'), t('Yakınsadı ne demek?')] : [t('Hangi numuneyi seçmeliyim?'), t('Bu ekranda ne yapıyorum?')];
    if (part.screen === 'pick') return [t('STEP dosyası ne?'), t('Bu ekranda ne yapıyorum?')];
    if (part.screen === 'setup' || part.screen === 'sizes' || part.screen === 'bodies') return [t('Nereyi sabitlemeliyim?'), t('Yükü nasıl girmeliyim?')];
    if (part.screen === 'mesh') return [t('Yakınsadı ne demek?'), t('Bu sonuç ne demek?')];
    if (part.screen === 'material') return [t('Hangi malzemeyi seçeyim?'), t('Akma gerilmesi ne demek?')];
    if (part.screen === 'crack') return [t('Parçam neden kırılmış olabilir?'), t('Bu ekranda ne yapıyorum?')];
    if (part.screen === 'many') return [t('Eğilen parçayı nasıl azaltırım?'), t('Bu ekranda ne yapıyorum?')];
    return [t('Bu sonuç ne demek?'), ...(part.doctorFits ? [t('Parçayı hafiflet ama sağlam kalsın')] : []), t('Hangi malzemeyi seçeyim?')];
  });

  async look(): Promise<void> {
    try {
      this.ai = await api.aiState();
      if (this.ai.on && this.ai.who === 'claude' && !this.claude) this.claude = await api.claudeState();
    } catch (e) { this.error = message(e); }
    this.#again();
  }
  /** while the browser is open for signing in */
  #again(): void {
    if (this.#poll) clearTimeout(this.#poll);
    this.#poll = this.ai?.chatgpt.waiting ? setTimeout(() => void this.look(), POLL_MS) : null;
  }
  async #set(what: () => Promise<api.AiState | void>): Promise<void> {
    this.error = null;
    try {
      this.ai = (await what()) ?? await api.aiState();
      if (this.ai.on && this.ai.who === 'claude') this.claude = await api.claudeState();
    } catch (e) { this.error = message(e); }
    this.#again();
  }
  signIn = (): Promise<void> => this.#set(api.signIn);
  giveUp = (): Promise<void> => this.#set(api.giveUp);
  /** what was said goes to no other account */
  signOut = (): Promise<void> => { this.clear(); return this.#set(api.signOut); };
  turn(on: boolean): Promise<void> { if (!on) this.halt(); return this.#set(() => api.saveAi({ ai: on ? 'on' : 'off' })); }
  choose(who: 'chatgpt' | 'claude'): Promise<void> { this.clear(); return this.#set(() => api.saveAi({ ai_who: who })); }

  /** An answer still on its way is not wanted any more. */
  halt(): void {
    this.#stop?.abort();
    this.#stop = null;
    if (this.busy) this.turns = this.turns.filter((q) => q.ready || q.who === 'me').slice(0, -1);
    this.busy = false;
  }
  clear(): void { this.halt(); this.turns = []; }

  async ask(text: string): Promise<void> {
    text = text.trim();
    if (!text || this.busy) return;
    const stop = this.#stop = new AbortController(), screen = screenNow(), id = part.view?.id;
    const talk = this.turns.filter((q) => !q.error && q.text).slice(-TALK).map((q) => ({ who: q.who, text: q.text.slice(0, 5000) }));
    this.busy = true;
    this.turns.push({ who: 'me', text, said: [], shown: 0, card: null, asks: [], error: null, ready: true }, { who: 'ai', text: '', said: [], shown: 0, card: null, asks: [], error: null, ready: false });
    const turn = this.turns[this.turns.length - 1];
    try {
      const got = await api.askAi(text, talk, screen, stop.signal);
      if (stop.signal.aborted) return;
      turn.said = pieces(got.text, screen.facts);
      turn.text = plain(turn.said);
      await this.#write(turn, stop.signal);
      if (stop.signal.aborted) return;
      turn.card = part.view?.id === id ? cardOf(got.card) : null;
      turn.asks = got.asks;
    } catch (e) {
      if (stop.signal.aborted) return;
      turn.error = message(e);
      if (e instanceof ApiError && e.field === 'ai_login') { this.claude = null; void this.look(); }
    }
    turn.ready = true;
    this.busy = false;
  }
  /** Written out in about a second, however long it is. */
  async #write(turn: Turn, gone: AbortSignal): Promise<void> {
    const n = turn.text.length;
    if (typeof matchMedia === 'undefined' || !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      for (let k = 1; k * STEP_MS < WRITE_MS && !gone.aborted; k++) {
        turn.shown = Math.ceil((n * k * STEP_MS) / WRITE_MS);
        await new Promise((f) => setTimeout(f, STEP_MS));
      }
    }
    turn.shown = n;
  }
  /** the last question once more */
  async retry(): Promise<void> {
    const me = this.turns.at(-2);
    if (this.busy || me?.who !== 'me') return;
    this.turns = this.turns.slice(0, -2);
    await this.ask(me.text);
  }
}
export const helper = new Helper();
