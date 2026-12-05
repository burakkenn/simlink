export type Theme = 'light' | 'dark';

function apply(t: Theme): void {
  document.documentElement.dataset.theme = t;
}

export async function loadTheme(): Promise<Theme> {
  let t: Theme = 'light';
  try {
    const r = await fetch('/api/settings');
    if (r.ok) {
      const data = await r.json();
      if (data.theme === 'dark') t = 'dark';
    }
  } catch {
    /* sunucu yoksa varsayılan açık tema */
  }
  apply(t);
  return t;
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
