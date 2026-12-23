import type { JobState } from '../lib/api';
import type { PartStatus } from './api';

export type PartJob = PartStatus;
export const ACTIVE: JobState[] = ['ANSYS açılıyor', 'çözülüyor'];
