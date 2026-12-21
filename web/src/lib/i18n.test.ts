import { afterEach, describe, expect, it } from 'vitest';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import catalogue from '../../../i18n/en.json';
import { rich, showLang, t, tr } from './i18n.svelte';
import { Translator } from './translate';
import { mdToHtml } from './markdown';
import { reportStem } from './save';
import { caseLabel, fileError, fitSummary, meshSummary, refineNote, timeRange } from './view';
import type { CalibStatus, CaseRow } from './api';

const all = new Translator(catalogue).entries;
const files = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
  e.isDirectory() ? files(join(dir, e.name)) : /\.(svelte|ts)$/.test(e.name) && !/\.test\.ts$/.test(e.name) ? [join(dir, e.name)] : []);
/** The Malzeme step (src/material) has its own test, with its own allow-lists. */
const shellFiles = () => files('src').filter((f) => !/[\\/]material[\\/]/.test(f));
const unquote = (s: string) => s.slice(1, -1).replace(/\\(['"`\\])/g, '$1');
/** Source without styles and comments. */
const code = (f: string) => readFileSync(f, 'utf8').replace(/<style[\s\S]*?<\/style>/g, '')
  .replace(/\/\*[\s\S]*?\*\/|<!--[\s\S]*?-->/g, '').replace(/(^|\s)\/\/.*$/gm, '$1');

afterEach(() => showLang('tr'));

/** Never shown as they are: the language's own name, and the states and flags the code compares with. */
const INTERNAL = ['Türkçe', 'boşta', 'ANSYS açılıyor', 'çözülüyor'];

describe('translations are complete', () => {
  it('every t(…) text has its English', () => {
    const missing: string[] = [];
    for (const f of shellFiles()) {
      for (const m of code(f).matchAll(/\bt\(\s*('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")/g)) {
        if (!all.has(unquote(m[1]))) missing.push(`${f}: ${unquote(m[1])}`);
      }
    }
    expect(missing).toEqual([]);
  });

  it('no Turkish text is written outside t(…), unless the catalogue knows it', () => {
    const missing: string[] = [];
    const known = new Set([...all.keys(), ...INTERNAL]);
    for (const f of shellFiles()) {
      if (f.endsWith('translate.ts')) continue; // the rule for automatic column names itself
      const rest = code(f).replace(/'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"/g, (s) =>
        (/[çğıöşüÇĞİÖŞÜ]/.test(s) && known.has(unquote(s)) ? "''" : s))
        .replace(/([{,]\s*)\p{L}+:/gu, '$1'); // names of the values given to t(…, { süre: … })
      rest.split('\n').forEach((line) => {
        if (/[çğıöşüÇĞİÖŞÜ]/.test(line) && !LATER.some((l) => line.includes(l))) missing.push(`${f}: ${line.trim()}`);
      });
    }
    expect(missing).toEqual([]);
  });
});

/** Sentences built in Turkish; the screen passes them through tr(…). */
const LATER = ['Rapor kaydedildi: ${', 'İndirilenler klasörüne indirildi: ${', 'Rapor hazırlanamadı (${', 'Sunucu hatası (${'];

const row = (over: Partial<CaseRow> = {}): CaseRow => ({ params: { d: 5 }, status: 'tamam', outputs: { F_max: 1 }, reference: null,
  ref_error_pct: null, mesh_change_pct: 1, flags: [], message: '', mesh_level: 1,
  mesh: [{ level: 0, n_elem: 10, value: 100, local: { seqv_max: 100, epeq_max: 1 } }, { level: 1, n_elem: 40, value: 101, local: { seqv_max: 105, epeq_max: 1.2 } }], ...over });

describe('English sentences', () => {
  it('reads naturally where the word order differs', () => {
    showLang('en');
    expect(refineNote(row({ unsettled: ['seqv_max', 'epeq_max'] }))).toBe('⚠ The force converged at mesh 2, but the '
      + 'maximum von Mises stress (5.0%) and maximum equivalent plastic strain (20.0%) in the model are still changing (limit 2%). Do not rely on these values yet.');
    expect(refineNote(row({ unsettled: ['F_max'] })))
      .toBe('⚠ At mesh 2 the force (1.0%) is still changing (limit 2%). Do not rely on this value yet.');
    expect(meshSummary([row()], 'F_max')).toBe('Mesh: F_max converged at mesh 2');
    expect(caseLabel([row(), row({ params: { d: 7 } })], 1)).toBe('Case 2 — d=7');
    expect(timeRange(150)).toBe('3–6 min');
    expect(fitSummary({ state: 'bitti', i: 9, old_pct: 4.8, best: { w: 0.5, pct: 0.9, settled: true, edge: false } } as CalibStatus))
      .toBe('✔ Fitted after 9 trials: mean difference from the test after the peak 0.9% (4.8% with the original estimate).');
    expect(reportStem('C:\\runs\\20261207-232249_tensile')).toBe('simlink_report_tensile_20261207-232249');
  });
  it('translates server messages and keeps file names', () => {
    showLang('en');
    expect(tr('Zaten bir çözüm sürüyor.')).toBe('A solution is already in progress.');
    expect(fileError('bos.csv: Dosya bulunamadı, tekrar yükle.')).toBe('bos.csv: File not found. Upload it again.');
    expect(tr("Geçersiz: delik çapı d=60 mm, 0 ile plaka genişliği W=50 mm arasında olmalı."))
      .toBe('Invalid: the hole diameter d=60 mm must be between 0 and the plate width W=50 mm.');
    expect(tr('something else')).toBe('something else');
  });
  it('translates the model description paragraph by paragraph', () => {
    showLang('en');
    expect(mdToHtml('**Model nasıl kuruluyor?**\n- Uzak uca F/(W·t) büyüklüğünde, dışa doğru çekme yükü\n  uygulanıyor (ANSYS\'te PRES = −F/(W·t)).', tr))
      .toBe('<p><strong>How is the model built?</strong></p><ul><li>An outward tensile load of magnitude F/(W·t) is applied to the far end (in ANSYS, PRES = −F/(W·t)).</li></ul>');
  });
  it('rich text escapes everything else', () => {
    expect(rich('**a** `b` <i>')).toBe('<b>a</b> <span class="mono">b</span> &lt;i&gt;');
    expect(t('Durum {n}', { n: 2 })).toBe('Durum 2');
  });
});
