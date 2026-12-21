import type { Lang } from './i18n.svelte';

export type Theme = 'light' | 'dark';

function apply(t: Theme): void {
  document.documentElement.dataset.theme = t;
}

export async function loadSettings(): Promise<{ theme: Theme; lang: Lang }> {
  let t: Theme = 'light';
  let lang: Lang = 'tr';
  try {
    const r = await fetch('/api/settings');
    if (r.ok) {
      const data = await r.json();
      if (data.theme === 'dark') t = 'dark';
      if (data.lang === 'en') lang = 'en';
    }
  } catch {
    /* sunucu yoksa varsayılan açık tema */
  }
  apply(t);
  return { theme: t, lang };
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
