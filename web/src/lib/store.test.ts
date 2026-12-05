import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

vi.mock('./api', async (orig) => {
  const real = await orig<typeof import('./api')>();
  return { ...real, startRun: vi.fn(), runStatus: vi.fn(), stopRun: vi.fn(), countCases: vi.fn() };
});

import * as api from './api';
import { AppState, POLL_MS } from './store.svelte';

const st = (state: api.JobState, i = 0): api.JobStatus => ({
  state, i, n: 2, rows: [], folder: null, error: null, template: 'plate', stopping: false,
});
const m = (f: unknown) => f as ReturnType<typeof vi.fn>;

function plate(): AppState {
  const s = new AppState();
  s.templates = [{ key: 'plate', title: 'Plaka', explanation_md: '', main_output: 'kt_net',
    params: [{ name: 'd', label: 'd', unit: 'mm', default: 10, min: 1, max: 90 }] }];
  s.selectTemplate('plate');
  return s;
}

beforeEach(() => {
  vi.useFakeTimers();
  for (const f of [api.startRun, api.runStatus, api.stopRun, api.countCases]) m(f).mockReset();
});
afterEach(() => vi.useRealTimers());

describe('AppState', () => {
  it('selectTemplate fills base from defaults', () => {
    expect(plate().base).toEqual({ d: 10 });
  });

  it('keeps each template sweep when switching back and forth', () => {
    const s = plate();
    s.templates = [...s.templates, { key: 'tensile', title: 'Çekme', explanation_md: '', main_output: 'F_max', params: [] }];
    s.toggleSweep('d');
    s.selectTemplate('tensile');
    expect(s.sweep).toEqual({});
    s.selectTemplate('plate');
    expect(s.sweep).toEqual({ d: [5, 20, 5] });
  });

  it('runStudy polls until a final state, then stops polling', async () => {
    const s = plate();
    m(api.startRun).mockResolvedValue(st('ANSYS açılıyor'));
    m(api.runStatus).mockResolvedValueOnce(st('çözülüyor', 1)).mockResolvedValueOnce(st('bitti', 2));
    await s.runStudy();
    expect(s.busy).toBe(true);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.job?.i).toBe(1);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.job?.state).toBe('bitti');
    expect(s.busy).toBe(false);
    await vi.advanceTimersByTimeAsync(POLL_MS * 3);
    expect(m(api.runStatus)).toHaveBeenCalledTimes(2);
  });

  it('a refused start shows the error and does not poll', async () => {
    const s = plate();
    m(api.startRun).mockRejectedValue(new api.ApiError('Önce malzemeyi yükle.', 'material', 422));
    await s.runStudy();
    expect(s.error).toEqual({ message: 'Önce malzemeyi yükle.', field: 'material' });
    await vi.advanceTimersByTimeAsync(POLL_MS * 2);
    expect(m(api.runStatus)).not.toHaveBeenCalled();
  });

  it('resumes polling for a job already running when the page opens', async () => {
    const s = plate();
    m(api.runStatus).mockResolvedValueOnce(st('çözülüyor', 1)).mockResolvedValueOnce(st('bitti', 2));
    await s.refreshJob();
    expect(s.busy).toBe(true);
    await vi.advanceTimersByTimeAsync(POLL_MS);
    expect(s.job?.state).toBe('bitti');
  });
});
