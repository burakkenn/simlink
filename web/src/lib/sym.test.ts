import { describe, expect, it } from 'vitest';
import { symHtml, symInHtml } from './sym';

describe('sym', () => {
  it('sets the small letters of result names below the line', () => {
    expect(symHtml('kt_net [-]')).toBe('K<sub>t,net</sub> [-]');
    expect(symHtml('Ölçü boyu L0, nu, numune')).toBe('Ölçü boyu L<sub>0</sub>, ν, numune');
    expect(symHtml('a<b sigma_max')).toBe('a&lt;b σ<sub>max</sub>');
  });
  it('leaves tags of rich text alone', () => {
    expect(symInHtml('<code class="eps_f">ε_f = 0.3</code>')).toBe('<code class="eps_f">ε<sub>f</sub> = 0.3</code>');
  });
});
