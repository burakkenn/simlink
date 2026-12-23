import type { Lang } from './i18n.svelte';

export type Theme = 'light' | 'dark';
export type Step = 'mat' | 'sim';
/** Simülasyon's two sides: Kendi parçan and Hazır numuneler */
export type Bay = 'own' | 'ready';

function apply(t: Theme): void {
  document.documentElement.dataset.theme = t;
}

export async function loadSettings(): Promise<{ theme: Theme; lang: Lang; step: Step; bay: Bay }> {
  let t: Theme = 'light';
  let lang: Lang = 'tr';
  let step: Step = 'mat';
  let bay: Bay = 'ready';
  try {
    const r = await fetch('/api/settings');
    if (r.ok) {
      const data = await r.json();
      if (data.theme === 'dark') t = 'dark';
      if (data.lang === 'en') lang = 'en';
      if (data.step === 'sim') step = 'sim';
      if (data.bay === 'own') bay = 'own';
    }
  } catch {
    /* sunucu yoksa varsayılan açık tema */
  }
  apply(t);
  return { theme: t, lang, step, bay };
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

async function save(what: Record<string, string>): Promise<void> {
  try {
    await fetch('/api/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(what) });
  } catch {
    /* kaydedilemese de bu oturumda geçerli */
  }
}
export const saveStep = (step: Step): Promise<void> => save({ step });
export const saveBay = (bay: Bay): Promise<void> => save({ bay });
