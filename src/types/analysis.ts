/**
 * Shared output contract agreed across frontend, AI pipeline, and backend teams.
 * Do not rename or merge original_speech and enriched_interpretation.
 */

export interface VisualEvidence {
  timestamp: number;
  frame_reference: string;
}

export interface AnalysisSegment {
  timestamp_start: number;
  timestamp_end: number;
  original_speech: string;
  detected_action: string | null;
  referenced_object: string | null;
  enriched_interpretation: string | null;
  visual_evidence: VisualEvidence | null;
  confidence: number | null;
  uncertainty: string | null;
}

export type AnalysisStatus =
  | 'idle'
  | 'uploading'
  | 'processing'
  | 'completed'
  | 'incomplete'
  | 'failed';

export interface AnalysisResult {
  video_id: string;
  status: AnalysisStatus;
  segments: AnalysisSegment[];
  /** Optional frontend display metadata (not required by the backend contract). */
  title?: string;
  duration?: number;
  source?: 'mock' | 'backend';
  error_message?: string | null;
}

export interface VisualEventItem {
  id: string;
  timestamp: number;
  frame_reference: string;
  detected_action: string;
  referenced_object: string | null;
  observation: string;
  clarity: 'clear' | 'low_clarity';
  linked_segment_index: number | null;
}

export interface Recipe {
  id: string;
  title: string;
  subtitle: string;
  region: string;
  prepTime: string;
  yield: string;
  sketch: 'chai' | 'halwa' | 'dal' | 'chutney';
  ingredients: string[];
  steps: string[];
  contextNote: string;
}
