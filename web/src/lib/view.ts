import type { CaseRow, JobStatus } from './api';
import { fmt } from './format';

/** Top-strip text for the job state. No "ready": ANSYS is only tried when Çöz is pressed. */
export function jobText(j: JobStatus | null, templateKey?: string): string {
  const busy = !!j && (j.state === 'ANSYS açılıyor' || j.state === 'çözülüyor');
  // a finished run of the other template says nothing about this screen
  if (!j || j.state === 'boşta' || (!busy && templateKey && j.template !== templateKey)) return 'Boşta · çözümde İTÜ VPN gerekir';
  if (j.stopping) return stopText(j);
  if (j.state === 'ANSYS açılıyor') return 'ANSYS açılıyor…';
  if (j.state === 'çözülüyor') return `Çözülüyor · ${j.i}/${j.n}`;
  if (j.state === 'bitti') return 'Bitti';
  if (j.state === 'durduruldu') return 'Durduruldu';
  return 'Hata';
}

/** Stop takes effect between cases; while ANSYS is still starting there is no case yet. */
export function stopText(j: JobStatus): string {
  return j.state === 'ANSYS açılıyor' ? 'Durduruluyor… (ANSYS açılınca)' : 'Durduruluyor… (bu durum bitince)';
}

/** The run card shows run errors; "genel" ones get their own line under it (App). */
export function runCardError(e: { message: string; field: string } | null): string | null {
  return e && e.field === 'run' ? e.message : null;
}

export const TEMPLATE_NAMES: Record<string, string> = {
  plate: 'Delikli plaka', tensile: 'Çekme numunesi', notched: 'Çentikli çekme',
};

export const solved = (rows: CaseRow[]) => rows.filter((r) => (r.status === 'tamam' || r.status === 'yakınsamadı') && Object.keys(r.outputs).length > 0);

export function heywood(dw: number): number {
  return 2 + (1 - dw) ** 3;
}

export const PICTURE_LABELS: Record<string, string> = {
  vonmises: 'von Mises gerilmesi',
  plastic: 'Plastik şekil değiştirme',
  deform: 'Yer değiştirme',
};

/** The run folder rides along so the browser never shows the previous run's image. */
export function pictureUrl(folder: string, name: string): string {
  return `/api/run/picture/${name}?run=${encodeURIComponent(folder)}`;
}

/** "Durum 2 — d=15": only the parameters that differ between the rows. */
export function caseLabel(rows: CaseRow[], i: number): string {
  const keys = Object.keys(rows[i].params).filter((k) => rows.some((r) => r.params[k] !== rows[i].params[k]));
  const bits = keys.map((k) => `${k}=${fmt(rows[i].params[k])}`);
  return `Durum ${i + 1}${bits.length ? ' — ' + bits.join(', ') : ''}`;
}

export type Origin = 'test' | 'elle';

/** Label next to a template box: where its value came from. */
export function paramBadge(origin: Origin | undefined, missing: string | undefined): { text: string; warn: boolean } | null {
  if (origin === 'elle') return { text: 'elle', warn: false };
  if (origin === 'test') return { text: 'testten', warn: false };
  if (missing) return { text: missing, warn: true };
  return null;
}
