import { it, expect } from 'vitest';
import { ZoomHistory } from './history';

it('undo/redo walk the list and push after undo drops the redo branch', () => {
  const h = new ZoomHistory('init');
  expect(h.canUndo).toBe(false);
  h.push('a'); h.push('b');
  expect(h.undo()).toBe('a');
  expect(h.undo()).toBe('init');
  expect(h.canUndo).toBe(false);
  expect(h.redo()).toBe('a');
  h.push('c');
  expect(h.canRedo).toBe(false);
  expect(h.undo()).toBe('a');
  expect(h.redo()).toBe('c');
  expect(h.redo()).toBe('c');
  h.reset('z');
  expect(h.canUndo).toBe(false);
  expect(h.current).toBe('z');
});
