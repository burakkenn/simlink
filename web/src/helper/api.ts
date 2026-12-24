import { ApiError } from '../lib/api';
import { lang } from '../lib/i18n.svelte';
import type { Screen } from './facts';

export interface AiState { on: boolean; who: 'chatgpt' | 'claude'; chatgpt: { signed: boolean; email: string; waiting: boolean; link: string | null; failed: 'denied' | 'plan' | 'offline' | 'late' | null } }
export type Kind = 'hole' | 'shaft' | 'round' | 'edge' | 'wall' | 'extent';
/** webapi/helper.py, Card: what it proposes; checked again by the page (cards.ts) */
export interface RawCard {
  kind: 'none' | 'plan' | 'load' | 'material' | 'show' | 'open'; goal: 'light' | 'strong' | null; least: number | null; keep: Kind[]; face: number | null; value: number | null;
  unit: 'N' | 'kg' | 'MPa' | null; dir: 'X' | 'Y' | 'Z' | 'n' | null; sign: 1 | -1 | null; material: string | null; change: number | null; screen: string | null;
}
export interface Reply { text: string; card: RawCard; asks: string[] }

async function call<T>(url: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, body === undefined ? { signal } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal });
  } catch {
    throw new ApiError('Sunucuya ulaşılamadı. SimLink penceresini kapatıp yeniden aç.');
  }
  if (r.ok) return r.json() as Promise<T>;
  const said = await r.json().then((b) => b.error, () => null);
  throw new ApiError(said?.message ?? `Sunucu hatası (${r.status}).`, said?.field, r.status);
}
export const aiState = () => call<AiState>('/api/ai');
export const claudeState = () => call<{ found: boolean; signed: boolean }>('/api/ai/claude');
export const signIn = () => call<AiState>('/api/ai/login', {});
export const giveUp = () => call<AiState>('/api/ai/cancel', {});
export const signOut = () => call<AiState>('/api/ai/logout', {});
export const askAi = (question: string, talk: { who: 'me' | 'ai'; text: string }[], screen: Screen, signal: AbortSignal) =>
  call<Reply>('/api/ai/ask', { question, talk, screen, lang: lang() }, signal);
export async function saveAi(what: { ai?: 'on' | 'off'; ai_who?: 'chatgpt' | 'claude' }): Promise<void> {
  const r = await fetch('/api/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(what) }).catch(() => null);
  if (!r?.ok) throw new ApiError('Sunucuya ulaşılamadı. SimLink penceresini kapatıp yeniden aç.');
}
