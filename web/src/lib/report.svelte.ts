/** Raporu kaydet. Kept outside the panel, so a report on its way is not lost when the screen changes. */
import { reportBlob } from './api';
import { reportStem, savedText, saveReport } from './save';

class Report {
  saving = $state(false);
  #said = $state.raw<{ folder: string; error: string | null; saved: string }>({ folder: '', error: null, saved: '' });

  /** what came of the last report, only for the run it was about */
  of(folder: string | null | undefined): { error: string | null; saved: string } {
    return folder === this.#said.folder ? this.#said : { error: null, saved: '' };
  }

  async save(folder: string, can: { pdf: boolean }, of: 'run' | 'part' = 'run'): Promise<void> {
    if (this.saving) return;
    this.saving = true;
    this.#said = { folder, error: null, saved: '' };
    try {
      this.#said = { folder, error: null, saved: savedText(await saveReport(reportStem(folder), (fmt) => reportBlob(fmt, folder, of), undefined, can)) };
    } catch (e) {
      this.#said = { folder, error: e instanceof Error ? e.message : String(e), saved: '' };
    } finally {
      this.saving = false;
    }
  }
}

export const report = new Report();
