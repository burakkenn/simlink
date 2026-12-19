/**
 * App tooltips in place of the browser's slow grey `title` balloon.
 *
 * `use:tip={text}` shows one shared bubble under the element after a short delay; once a bubble
 * has just been open, the next one opens at once (moving along a toolbar feels quick).
 * The text also goes into `aria-description`, so screen readers keep what `title` gave them.
 */
const DELAY = 250; // ms before the first bubble
const WARM = 400; // ms after a bubble closes during which the next opens instantly

let bubble: HTMLDivElement | null = null;
let owner: HTMLElement | null = null;
let timer: ReturnType<typeof setTimeout> | null = null;
let lastHide = -Infinity;

function bubbleEl(): HTMLDivElement {
  if (!bubble) {
    bubble = document.createElement('div');
    bubble.className = 'tip-bubble';
    bubble.setAttribute('role', 'tooltip');
    bubble.setAttribute('aria-hidden', 'true'); // the element itself carries the text
    document.body.append(bubble);
    window.addEventListener('scroll', hide, true);
  }
  return bubble;
}

function place(target: HTMLElement) {
  const b = bubbleEl();
  const r = target.getBoundingClientRect();
  const w = b.offsetWidth, h = b.offsetHeight;
  const left = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), window.innerWidth - w - 8);
  let top = r.bottom + 8;
  if (top + h > window.innerHeight - 8) top = r.top - h - 8;
  b.style.left = `${left}px`;
  b.style.top = `${top}px`;
}

function clear() {
  if (timer) clearTimeout(timer);
  timer = null;
}

function show(target: HTMLElement, text: string) {
  const b = bubbleEl();
  b.dataset.instant = performance.now() - lastHide < WARM ? '1' : '';
  b.textContent = text;
  owner = target;
  place(target);
  b.classList.add('on');
}

function hide() {
  clear();
  if (!owner) return;
  owner = null;
  bubble?.classList.remove('on');
  lastHide = performance.now();
}

export function tip(node: HTMLElement, text?: string | null) {
  let current = text ?? '';
  const describe = () => (current ? node.setAttribute('aria-description', current) : node.removeAttribute('aria-description'));
  describe();

  const open = () => {
    if (!current) return;
    clear();
    const warm = owner !== null || performance.now() - lastHide < WARM;
    timer = setTimeout(() => show(node, current), warm ? 0 : DELAY);
  };
  const close = () => (owner === node ? hide() : clear());
  const focus = () => { if (node.matches(':focus-visible')) open(); };
  const key = (e: KeyboardEvent) => { if (e.key === 'Escape') hide(); };

  node.addEventListener('pointerenter', open);
  node.addEventListener('pointerleave', close);
  node.addEventListener('pointerdown', hide);
  node.addEventListener('focusin', focus);
  node.addEventListener('focusout', close);
  node.addEventListener('keydown', key);

  return {
    update(next?: string | null) {
      current = next ?? '';
      describe();
      if (owner === node) {
        if (current) { bubbleEl().textContent = current; place(node); } else hide();
      }
    },
    destroy() {
      node.removeEventListener('pointerenter', open);
      node.removeEventListener('pointerleave', close);
      node.removeEventListener('pointerdown', hide);
      node.removeEventListener('focusin', focus);
      node.removeEventListener('focusout', close);
      node.removeEventListener('keydown', key);
      if (owner === node) hide(); else clear();
    },
  };
}
