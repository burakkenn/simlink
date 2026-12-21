/** Linear undo/redo list of zoom ranges. Pushing after an undo drops the redo branch. */
export class ZoomHistory<T> {
  private list: T[];
  private i = 0;

  constructor(initial: T) {
    this.list = [initial];
  }

  get canUndo(): boolean { return this.i > 0; }
  get canRedo(): boolean { return this.i < this.list.length - 1; }
  get initial(): T { return this.list[0]; }
  get current(): T { return this.list[this.i]; }

  push(r: T): void {
    this.list = this.list.slice(0, this.i + 1);
    this.list.push(r);
    this.i = this.list.length - 1;
  }

  undo(): T { if (this.canUndo) this.i--; return this.current; }
  redo(): T { if (this.canRedo) this.i++; return this.current; }

  reset(initial: T): void {
    this.list = [initial];
    this.i = 0;
  }
}
