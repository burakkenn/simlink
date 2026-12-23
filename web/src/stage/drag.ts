/** Pointer and wheel on the area over the specimen. */
export interface DragTarget {
  /** the pointer went down / up; what was turned stays where it was let go */
  hold(down: boolean): void;
  /** moved by dx, dy pixels */
  move(dx: number, dy: number): void;
  /** multiply the zoom; false: there is nothing to zoom now, the page may scroll */
  zoomBy(factor: number): boolean;
}

/** radians the specimen turns for each pixel of a drag */
export const TURN = 0.0077;

/** Returns a function that lets go of the element again. */
export function dragOn(el: HTMLElement, target: DragTarget): () => void {
  let id: number | null = null, x = 0, y = 0;
  const down = (e: PointerEvent) => {
    if (id !== null || e.button !== 0) return;
    id = e.pointerId; x = e.clientX; y = e.clientY;
    el.setPointerCapture(id);
    target.hold(true);
  };
  const move = (e: PointerEvent) => {
    if (e.pointerId !== id) return;
    target.move(e.clientX - x, e.clientY - y);
    x = e.clientX; y = e.clientY;
  };
  const up = (e: PointerEvent) => {
    if (e.pointerId !== id) return;
    id = null;
    target.hold(false);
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
    if (id !== null) target.hold(false);
    id = null;
    el.style.touchAction = touch;
    el.removeEventListener('pointerdown', down);
    el.removeEventListener('pointermove', move);
    el.removeEventListener('pointerup', up);
    el.removeEventListener('pointercancel', up);
    el.removeEventListener('wheel', wheel);
  };
}
