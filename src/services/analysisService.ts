import { MOCK_ANALYSIS_RESULT } from '../data/mockResults';
import { MOCK_VISUAL_EVENTS } from '../data/mockVisualEvents';
import { AnalysisResult, VisualEventItem } from '../types';
import { apiRequest, IS_MOCK_MODE } from './api';

export interface AnalysisBundle {
  result: AnalysisResult;
  visualEvents: VisualEventItem[];
}

/**
 * Fetches structured multimodal analysis matching the agreed shared JSON contract.
 * Falls back to clearly labelled mock data when no backend URL is configured.
 */
export async function fetchAnalysis(videoId?: string): Promise<AnalysisBundle> {
  if (IS_MOCK_MODE || !videoId || videoId.startsWith('mock_')) {
    await new Promise((resolve) => setTimeout(resolve, 220));
    return {
      result: {
        ...MOCK_ANALYSIS_RESULT,
        video_id: videoId && videoId.startsWith('mock_') ? videoId : MOCK_ANALYSIS_RESULT.video_id,
        source: 'mock',
      },
      visualEvents: MOCK_VISUAL_EVENTS,
    };
  }

  // Real backend adapter — path to be finalised with backend teammate.
  const raw = await apiRequest<any>(`/transcript/${encodeURIComponent(videoId)}`);
  const result: AnalysisResult = {
    video_id: raw.video_id,
    title: raw.title,
    status:
      raw.status === 'completed' ? 'completed' : raw.status === 'failed' ? 'failed' : 'processing',
    segments: raw.enriched_interpretations.map((i: any) => {
      const ev = i.visual_evidence?.[0];
      const action = i.visual_evidence?.find((e: any) => e.category === 'action');
      const obj = i.visual_evidence?.find((e: any) => e.category === 'object');
      return {
        timestamp_start: i.start_time,
        timestamp_end: i.end_time,
        original_speech: i.original_text,
        detected_action: action?.observation ?? null,
        referenced_object: obj?.observation ?? null,
        enriched_interpretation: i.context_added ? i.enriched_text : null,
        visual_evidence: ev ? { timestamp: ev.timestamp, frame_reference: ev.frame_id } : null,
        confidence: i.confidence,
        uncertainty: i.uncertainty,
      };
    }),
  };
  const visualEvents: VisualEventItem[] = result.segments
    .map((segment, index): VisualEventItem | null => {
      if (!segment.visual_evidence) return null;
      return {
        id: `evt_${index + 1}`,
        timestamp: segment.visual_evidence.timestamp,
        frame_reference: segment.visual_evidence.frame_reference,
        detected_action: segment.detected_action ?? 'No action label reported',
        referenced_object: segment.referenced_object,
        observation:
          segment.uncertainty ??
          'Visual observation returned from backend pipeline.',
        clarity: segment.uncertainty ? 'low_clarity' : 'clear',
        linked_segment_index: index,
      };
    })
    .filter((item): item is VisualEventItem => item !== null);

  return {
    result: { ...result, source: 'backend' },
    visualEvents,
  };
}
