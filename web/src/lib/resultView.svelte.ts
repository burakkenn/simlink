/**
 * What the result shows: one case for the curve, the 3D, the numbers, the mesh page and the table, one colour kind,
 * one point on the curve. All of it belongs to a run (its folder), so a new run starts afresh and nothing has to be reset.
 */
import { runScene, type CaseRow, type JobStatus } from './api';
import { PICTURE_LABELS, solved } from './view';
import { decodeScene, type Scene3D } from '../stage/result';

/** none: this case has no 3D file */
export type SceneState = 'none' | 'loading' | 'ready' | 'failed';
interface Choice { folder: string; i: number | null; kind: string; cut: boolean }

export class Look {
  readonly #app: { readonly rows: CaseRow[]; readonly job: JobStatus | null };
  #choice = $state.raw<Choice>({ folder: '', i: null, kind: 'vonmises', cut: false });
  #pos = $state.raw<{ of: string; at: number | null }>({ of: '', at: null });
  #got = $state.raw<{ of: string; scene: Scene3D | null }>({ of: '', scene: null });
  #asking: { of: string; stop: AbortController; done: Promise<void> } | null = null;

  constructor(app: { readonly rows: CaseRow[]; readonly job: JobStatus | null }) { this.#app = app; }

  get #folder(): string { return this.#app.job?.folder ?? ''; }
  get #now(): Choice {
    const c = this.#choice;
    return c.folder === this.#folder ? c : { folder: this.#folder, i: null, kind: 'vonmises', cut: false };
  }

  /** the case on screen: the chosen one, else the first with a result */
  get i(): number {
    const { rows } = this.#app, { i } = this.#now;
    if (i !== null && i < rows.length) return i;
    const first = solved(rows)[0];
    return first ? rows.indexOf(first) : 0;
  }
  set i(i: number) { this.#choice = { ...this.#now, i }; }
  get row(): CaseRow | null { return this.#app.rows[this.i] ?? null; }

  /** the kinds that can be shown: of the 3D file, before it (or without one) of the pictures */
  get kinds(): string[] {
    const has = this.scene?.kinds ?? Object.keys(this.row?.pictures ?? {});
    return Object.keys(PICTURE_LABELS).filter((k) => has.includes(k));
  }
  get kind(): string {
    const { kind } = this.#now, { kinds } = this;
    return !kinds.length || kinds.includes(kind) ? kind : kinds[0];
  }
  set kind(kind: string) { this.#choice = { ...this.#now, kind }; }

  /** İçini göster */
  get cut(): boolean { return this.#now.cut; }
  set cut(cut: boolean) { this.#choice = { ...this.#now, cut }; }

  /** one mesh of one case of one run */
  get #solution(): string { return JSON.stringify([this.#folder, this.i, this.row?.mesh_level ?? 0]); }
  /** the scrubber; null: the end of the curve */
  get pos(): number | null { return this.#pos.of === this.#solution ? this.#pos.at : null; }
  set pos(at: number | null) { this.#pos = { of: this.#solution, at }; }

  /** which 3D file belongs on screen; '' when the case has none */
  get sceneKey(): string { return this.row?.scene ? `${this.#solution} ${this.row.scene}` : ''; }
  get scene(): Scene3D | null { return this.sceneKey && this.#got.of === this.sceneKey ? this.#got.scene : null; }
  get sceneState(): SceneState {
    if (!this.sceneKey) return 'none';
    return this.#got.of !== this.sceneKey ? 'loading' : this.#got.scene ? 'ready' : 'failed';
  }

  /** Fetches the file of the case on screen unless it is here or on its way. A file that comes late is dropped. */
  load(): Promise<void> {
    const of = this.sceneKey, name = this.row?.scene;
    if (this.#asking?.of === of) return this.#asking.done;
    this.#asking?.stop.abort();
    this.#asking = null;
    if (!name || this.scene) return Promise.resolve();
    const stop = new AbortController();
    const done = runScene(name, this.#folder, this.row?.mesh_level ?? 0, stop.signal).then(decodeScene).catch((e: unknown) => {
      if (!stop.signal.aborted) console.warn(`3D result ${name} did not open:`, e);
      return null;
    }).then((scene) => {
      if (stop.signal.aborted) return;
      this.#asking = null;
      this.#got = { of, scene };
    });
    this.#asking = { of, stop, done };
    return done;
  }
}
