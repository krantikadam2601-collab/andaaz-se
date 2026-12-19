import { AnalysisSegment } from '../types';

/**
 * Sample transcript and multimodal mock segments strictly matching
 * the agreed shared output contract.
 * Original speech is always preserved verbatim.
 */
export const MOCK_SEGMENTS: AnalysisSegment[] = [
  {
    timestamp_start: 2.0,
    timestamp_end: 6.0,
    original_speech: 'Keep it moving slowly so nothing sticks.',
    detected_action: 'Person stirs batter clockwise with a wooden spoon',
    referenced_object: 'Wooden spoon',
    enriched_interpretation:
      'Stir the batter slowly in a steady clockwise motion with the wooden spoon so it does not stick to the bowl.',
    visual_evidence: {
      timestamp: 3.4,
      frame_reference: 'frame_002',
    },
    confidence: 0.89,
    uncertainty: null,
  },
  {
    timestamp_start: 12.0,
    timestamp_end: 15.0,
    original_speech: 'Add a little more',
    detected_action: 'Person adds sugar to a bowl',
    referenced_object: 'Sugar',
    enriched_interpretation: 'Add a little more sugar to the mixture',
    visual_evidence: {
      timestamp: 12.5,
      frame_reference: 'frame_001',
    },
    confidence: null,
    uncertainty: null,
  },
  {
    timestamp_start: 21.0,
    timestamp_end: 25.5,
    original_speech: 'Turn it down right about here.',
    detected_action: 'Person turns the stovetop dial toward the low flame position',
    referenced_object: 'Stovetop heat dial',
    enriched_interpretation:
      'Reduce the stovetop flame to a low simmer setting when the mixture reaches this stage.',
    visual_evidence: {
      timestamp: 22.8,
      frame_reference: 'frame_003',
    },
    confidence: 0.82,
    uncertainty: null,
  },
  {
    timestamp_start: 31.0,
    timestamp_end: 35.0,
    original_speech: 'Just a pinch of this one.',
    detected_action: 'Person reaches toward a small jar partially obscured by steam',
    referenced_object: null,
    enriched_interpretation:
      'Add a pinch of the spice from the jar, though the jar label is not clearly readable in the video.',
    visual_evidence: {
      timestamp: 32.6,
      frame_reference: 'frame_004',
    },
    confidence: 0.41,
    uncertainty:
      'Steam and hand position occlude the container label; the specific spice cannot be confirmed from visual evidence.',
  },
  {
    timestamp_start: 41.0,
    timestamp_end: 46.0,
    original_speech: 'Let it rest for two minutes before serving.',
    detected_action: null,
    referenced_object: null,
    enriched_interpretation: null,
    visual_evidence: null,
    confidence: null,
    uncertainty:
      'No visual frame evidence is attached to this segment; only the original spoken instruction is available.',
  },
];
