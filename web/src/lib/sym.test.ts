import { describe, expect, it } from 'vitest';
import { symHtml, symInHtml } from './sym';

describe('sym', () => {
  it('sets Rp0,2 and εp with small letters', () => {
    expect(symHtml('Rp0,2 bu E ile bulunur')).toBe('R<sub>p0,2</sub> bu E ile bulunur');
    expect(symHtml('Rp0.2 & εp (–)')).toBe('R<sub>p0.2</sub> &amp; ε<sub>p</sub> (–)');
    expect(symHtml('εpsilon')).toBe('εpsilon');
  });
  it('leaves tags alone', () => {
    expect(symInHtml('<b title="Rp0,2">Rp0,2</b>')).toBe('<b title="Rp0,2">R<sub>p0,2</sub></b>');
  });
});
