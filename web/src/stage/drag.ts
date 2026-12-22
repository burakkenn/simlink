/** Pointer and wheel on the area over the specimen. */
export interface DragTarget {
  /** the pointer went down / up; `resting`: it stood still before it was lifted, so nothing coasts on */
  hold(down: boolean, resting: boolean): void;
  /** moved by dx, dy pixels in dt seconds */
  move(dx: number, dy: number, dt: number): void;
  /** multiply the zoom; false: there is nothing to zoom now, the page may scroll */
  zoomBy(factor: number): boolean;
}

/** Returns a function that lets go of the element again. */
export function dragOn(el: HTMLElement, target: DragTarget): () => void {
  let id: number | null = null, x = 0, y = 0, time = 0;
  const down = (e: PointerEvent) => {
    if (id !== null || e.button !== 0) return;
    id = e.pointerId; x = e.clientX; y = e.clientY; time = e.timeStamp;
    el.setPointerCapture(id);
    target.hold(true, false);
  };
  const move = (e: PointerEvent) => {
    if (e.pointerId !== id) return;
    target.move(e.clientX - x, e.clientY - y, Math.max(0.004, (e.timeStamp - time) / 1000));
    x = e.clientX; y = e.clientY; time = e.timeStamp;
  };
  const up = (e: PointerEvent) => {
    if (e.pointerId !== id) return;
    id = null;
    target.hold(false, e.timeStamp - time > 80);
  };
  const wheel = (e: WheelEvent) => {
    if (target.zoomBy(Math.exp(-e.deltaY * 0.0015))) e.preventDefault();
  };
  const touch = el.style.touchAction;
  el.style.touchAction = 'none'; // a finger turns the specimen instead of scrolling
  el.addEventListener('pointerdown', down);
  el.addEventListener('pointermove', move);
  el.addEventListener('pointerup', up);
  el.addEventListener('pointercancel', up);
  el.addEventListener('wheel', wheel, { passive: false });
  return () => {
    if (id !== null) target.hold(false, true);
    id = null;
    el.style.touchAction = touch;
    el.removeEventListener('pointerdown', down);
    el.removeEventListener('pointermove', move);
    el.removeEventListener('pointerup', up);
    el.removeEventListener('pointercancel', up);
    el.removeEventListener('wheel', wheel);
  };
}
