/**
 * Sliding selection for a segmented control: one pill sits behind the chosen option and glides
 * to the next one (200 ms; instant when the system asks for reduced motion, via base.css).
 *
 * `use:segPill={'.on'}` on the group; the argument finds the chosen option. No match (e.g. mixed
 * specimens) hides the pill. The chosen option itself keeps only its text colour.
 */
/** Where `el` sits inside `root`, from layout offsets: unlike screen boxes these ignore a press
 * (scale) on the option and the A0 popup's opening scale. */
function offsetIn(el: HTMLElement, root: HTMLElement): [number, number] {
  let x = 0, y = 0;
  for (let e: HTMLElement | null = el; e && e !== root; e = e.offsetParent as HTMLElement | null) {
    x += e.offsetLeft;
    y += e.offsetTop;
  }
  return [x, y];
}

export function segPill(node: HTMLElement, selector: string) {
  let sel = selector;
  const pill = document.createElement('span');
  pill.className = 'seg-pill';
  pill.setAttribute('aria-hidden', 'true');
  node.prepend(pill);
  node.classList.add('has-pill');

  const place = () => {
    const on = node.querySelector<HTMLElement>(sel);
    if (!on) { pill.style.opacity = '0'; return; }
    const [x, y] = offsetIn(on, node);
    pill.style.opacity = on.matches(':disabled') ? '0.45' : '1'; // matches the faded option
    pill.style.width = `${on.offsetWidth}px`;
    pill.style.height = `${on.offsetHeight}px`;
    pill.style.transform = `translate(${x}px, ${y}px)`;
  };

  place();
  // the first placement is not animated; moves after it are
  const raf = requestAnimationFrame(() => pill.classList.add('ready'));
  const mo = new MutationObserver(place);
  mo.observe(node, { subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'aria-selected', 'aria-pressed', 'disabled'] });
  const ro = new ResizeObserver(place); // a new language changes the option widths
  ro.observe(node);

  return {
    update(next: string) { sel = next; place(); },
    destroy() { cancelAnimationFrame(raf); mo.disconnect(); ro.disconnect(); pill.remove(); },
  };
}
