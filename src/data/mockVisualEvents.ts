import { VisualEventItem } from '../types';

export const MOCK_VISUAL_EVENTS: VisualEventItem[] = [
  {
    id: 'evt_001',
    timestamp: 3.4,
    frame_reference: 'frame_002',
    detected_action: 'Person stirs batter clockwise with a wooden spoon',
    referenced_object: 'Wooden spoon',
    observation: 'Steady circular wrist motion inside a ceramic bowl on the counter.',
    clarity: 'clear',
    linked_segment_index: 0,
  },
  {
    id: 'evt_002',
    timestamp: 12.5,
    frame_reference: 'frame_001',
    detected_action: 'Person adds sugar to a bowl',
    referenced_object: 'Sugar',
    observation: 'Tilted spoon pours white granules from near a labelled sugar jar into the stoneware bowl.',
    clarity: 'clear',
    linked_segment_index: 1,
  },
  {
    id: 'evt_003',
    timestamp: 22.8,
    frame_reference: 'frame_003',
    detected_action: 'Person turns the stovetop dial toward the low flame position',
    referenced_object: 'Stovetop heat dial',
    observation: 'Knob rotates counter-clockwise toward LOW as flame height visibly drops.',
    clarity: 'clear',
    linked_segment_index: 2,
  },
  {
    id: 'evt_004',
    timestamp: 32.6,
    frame_reference: 'frame_004',
    detected_action: 'Person reaches toward a small jar partially obscured by steam',
    referenced_object: null,
    observation: 'Container silhouette is visible, but rising steam covers the front label.',
    clarity: 'low_clarity',
    linked_segment_index: 3,
  },
];
