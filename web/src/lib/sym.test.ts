import { describe, expect, it } from 'vitest';
import { symHtml, symInHtml } from './sym';

describe('sym', () => {
  it('sets the small letters of result names below the line', () => {
    expect(symHtml('kt_net [-]')).toBe('K<sub>t,net</sub> [-]');
    expect(symHtml('Ölçü boyu L0, nu, numune')).toBe('Ölçü boyu L<sub>0</sub>, ν, numune');
    expect(symHtml('a<b sigma_max')).toBe('a&lt;b σ<sub>max</sub>');
  });
  it('sets Rp0,2 and εp with small letters', () => {
    expect(symHtml('Rp0,2 bu E ile bulunur')).toBe('R<sub>p0,2</sub> bu E ile bulunur');
    expect(symHtml('Rp0.2 & εp (–)')).toBe('R<sub>p0.2</sub> &amp; ε<sub>p</sub> (–)');
    expect(symHtml('εpsilon')).toBe('εpsilon');
  });
  it('leaves tags of rich text alone', () => {
    expect(symInHtml('<code class="eps_f">ε_f = 0.3</code>')).toBe('<code class="eps_f">ε<sub>f</sub> = 0.3</code>');
    expect(symInHtml('<b title="Rp0,2">Rp0,2</b>')).toBe('<b title="Rp0,2">R<sub>p0,2</sub></b>');
  });
});
