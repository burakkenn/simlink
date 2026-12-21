import { afterEach, describe, expect, it } from 'vitest';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import catalogue from '../../../../i18n/en.json';
import { rich, showLang, t, tr } from '../../lib/i18n.svelte';
import { Translator } from '../../lib/translate';
import { num } from './format';
import { summaryName } from './save';

const all = new Translator(catalogue).entries;
const files = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
  e.isDirectory() ? files(join(dir, e.name)) : /\.(svelte|ts)$/.test(e.name) && !/\.test\.ts$/.test(e.name) ? [join(dir, e.name)] : []);
const unquote = (s: string) => s.slice(1, -1).replace(/\\(['"`\\])/g, '$1');
/** Source without styles and comments. */
const code = (f: string) => readFileSync(f, 'utf8').replace(/<style[\s\S]*?<\/style>/g, '')
  .replace(/\/\*[\s\S]*?\*\/|<!--[\s\S]*?-->/g, '').replace(/(^|\s)\/\/.*$/gm, '$1');

afterEach(() => showLang('tr'));

describe('translations are complete', () => {
  it('every t(…) text has its English', () => {
    const missing: string[] = [];
    for (const f of files('src/material')) {
      for (const m of code(f).matchAll(/\bt\(\s*('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")/g)) {
        if (!all.has(unquote(m[1]))) missing.push(`${f}: ${unquote(m[1])}`);
      }
    }
    expect(missing).toEqual([]);
  });

  it('no Turkish text is written outside t(…), unless the catalogue knows it', () => {
    const missing: string[] = [];
    const known = new Set([...all.keys(), 'uyarı', 'Türkçe']); // a note's kind; the language's own name
    for (const f of files('src/material')) {
      if (f.endsWith('translate.ts')) continue; // the rule for automatic column names itself
      const rest = code(f).replace(/'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"/g, (s) =>
        (/[çğıöşüÇĞİÖŞÜ]/.test(s) && known.has(unquote(s)) ? "''" : s));
      rest.split('\n').forEach((line) => {
        if (/[çğıöşüÇĞİÖŞÜ]/.test(line) && !LATER.some((l) => line.includes(l))) missing.push(`${f}: ${line.trim()}`);
      });
    }
    expect(missing).toEqual([]);
  });
});

/** Sentences the store and the API build in Turkish; the screen passes them through tr(…). */
const LATER = ['En fazla ${MAX_FILES}', 'En fazla ${Math.max', 'Okunamadı: ${', 'açılamadı: dosyası artık yok', 'Sunucu hatası (${'];

describe('tr', () => {
  it('translates finished sentences in both directions of nesting', () => {
    showLang('en');
    expect(tr('Hollomon modeli eğriye uydurulamadı: Hollomon için yeterli plastik veri yok.'))
      .toBe('The Hollomon model could not be fitted: Not enough plastic data for the Hollomon fit.');
    expect(tr('En fazla 30 dosya birlikte yüklenebilir.')).toBe('You can upload up to 30 files at once.');
    expect(tr('En fazla 26 dosya daha ekleyebilirsin (şu an 4 numune var).')).toBe('You can add up to 26 more files (currently 4 specimens).');
    expect(tr('Okunamadı: a.csv, b.csv')).toBe('Could not be read: a.csv, b.csv');
    expect(tr('"B1" açılamadı: dosyası artık yok, tekrar yükle.'))
      .toBe('"B1" could not be opened: its file is no longer available. Upload it again.');
    expect(tr('Sunucu hatası (500).')).toBe('Server error (500).');
    expect(tr('Kopma noktası Swift–Voce aralığının dışında; α = 0,35 ile sınırlandı.')).toContain('limited to 0.35');
    expect([1, 2].map((n) => t('{n} numune', { n }))).toEqual(['1 specimen', '2 specimens']);
    expect(tr('something else')).toBe('something else');
    showLang('tr');
    expect(tr('Sunucu hatası (500).')).toBe('Sunucu hatası (500).');
  });
});

describe('language of the screen', () => {
  it('changes text, decimal mark and file names, not the number', () => {
    expect([t('Sonuçlar'), num(72.71, 1), summaryName('a.csv', 3)]).toEqual(['Sonuçlar', '72,7', 'a_ortalama_3_numune_ozet.xlsx']);
    showLang('en');
    expect([t('Sonuçlar'), num(72.71, 1), summaryName('a.csv', 3)]).toEqual(['Results', '72.7', 'a_mean_3_specimens_summary.xlsx']);
  });
  it('rich text escapes everything else', () => {
    expect(rich('**a** `b` <i>')).toBe('<b>a</b> <span class="mono">b</span> &lt;i&gt;');
  });
});
