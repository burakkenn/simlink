import type { Lang } from './i18n.svelte';

export type Theme = 'light' | 'dark';
export type Step = 'mat' | 'sim';

function apply(t: Theme): void {
  document.documentElement.dataset.theme = t;
}

export async function loadSettings(): Promise<{ theme: Theme; lang: Lang; step: Step }> {
  let t: Theme = 'light';
  let lang: Lang = 'tr';
  let step: Step = 'mat';
  try {
    const r = await fetch('/api/settings');
    if (r.ok) {
      const data = await r.json();
      if (data.theme === 'dark') t = 'dark';
      if (data.lang === 'en') lang = 'en';
      if (data.step === 'sim') step = 'sim';
    }
  } catch {
    /* sunucu yoksa varsayılan açık tema */
  }
  apply(t);
  return { theme: t, lang, step };
}

export async function setTheme(t: Theme): Promise<void> {
  apply(t);
  try {
    await fetch('/api/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ theme: t }),
    });
  } catch {
    /* kaydedilemese de tema bu oturumda geçerli */
  }
}

export async function saveStep(step: Step): Promise<void> {
  try {
    await fetch('/api/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ step }),
    });
  } catch {
    /* kaydedilemese de adım bu oturumda geçerli */
  }
}
