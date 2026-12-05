import type { CaseRow, JobStatus } from './api';

/** Top-strip text for the job state. No "ready": ANSYS is only tried when Çöz is pressed. */
export function jobText(j: JobStatus | null, templateKey?: string): string {
  const busy = !!j && (j.state === 'ANSYS açılıyor' || j.state === 'çözülüyor');
  // a finished run of the other template says nothing about this screen
  if (!j || j.state === 'boşta' || (!busy && templateKey && j.template !== templateKey)) return 'Boşta · çözümde İTÜ VPN gerekir';
  if (j.stopping) return 'Durduruluyor… (bu durum bitince)';
  if (j.state === 'ANSYS açılıyor') return 'ANSYS açılıyor…';
  if (j.state === 'çözülüyor') return `Çözülüyor · ${j.i}/${j.n}`;
  if (j.state === 'bitti') return 'Bitti';
  if (j.state === 'durduruldu') return 'Durduruldu';
  return 'Hata';
}

export const solved = (rows: CaseRow[]) => rows.filter((r) => (r.status === 'tamam' || r.status === 'yakınsamadı') && Object.keys(r.outputs).length > 0);

export function heywood(dw: number): number {
  return 2 + (1 - dw) ** 3;
}
