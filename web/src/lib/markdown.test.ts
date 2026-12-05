import { describe, it, expect } from 'vitest';
import { mdToHtml } from './markdown';

describe('mdToHtml', () => {
  it('bold, code and paragraphs', () => {
    expect(mdToHtml('**Kt** ve `PLANE183`\n\nikinci')).toBe('<p><strong>Kt</strong> ve <code>PLANE183</code></p><p>ikinci</p>');
  });
  it('lists', () => {
    expect(mdToHtml('Adımlar:\n- bir\n- iki')).toBe('<p>Adımlar:</p><ul><li>bir</li><li>iki</li></ul>');
    expect(mdToHtml('1. bir\n2. iki')).toBe('<ol><li>bir</li><li>iki</li></ol>');
  });
  it('escapes html', () => {
    expect(mdToHtml('<script>x</script> a < b')).toBe('<p>&lt;script&gt;x&lt;/script&gt; a &lt; b</p>');
  });
});

describe('mdToHtml on template text', () => {
  it('joins wrapped lines of paragraphs and list items', () => {
    expect(mdToHtml('**Başlık**\n- bir\n  devam\n- iki\n\nson\nsatır'))
      .toBe('<p><strong>Başlık</strong></p><ul><li>bir devam</li><li>iki</li></ul><p>son satır</p>');
  });
});
