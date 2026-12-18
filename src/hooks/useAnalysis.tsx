import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { MOCK_ANALYSIS_RESULT } from '../data/mockResults';
import { MOCK_VISUAL_EVENTS } from '../data/mockVisualEvents';
import { fetchAnalysis } from '../services/analysisService';
import { AnalysisResult, VisualEventItem } from '../types';

interface UploadedVideoMeta {
  url: string;
  name: string;
  size: number;
  duration: number | null;
  videoId: string;
}

interface AnalysisContextValue {
  analysis: AnalysisResult;
  visualEvents: VisualEventItem[];
  isLoading: boolean;
  error: string | null;
  selectedSegmentIndex: number;
  selectedEventId: string | null;
  uploadedVideo: UploadedVideoMeta | null;
  selectSegment: (index: number) => void;
  selectEvent: (eventId: string) => void;
  setUploadedVideo: (meta: UploadedVideoMeta | null) => void;
  reloadMockAnalysis: () => Promise<void>;
  loadAnalysisById: (videoId: string) => Promise<void>;
}

const AnalysisContext = createContext<AnalysisContextValue | null>(null);

export const AnalysisProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [analysis, setAnalysis] = useState<AnalysisResult>(MOCK_ANALYSIS_RESULT);
  const [visualEvents, setVisualEvents] = useState<VisualEventItem[]>(MOCK_VISUAL_EVENTS);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Start on segment 1 ("Add a little more" -> sugar) as the hero teaching example
  const [selectedSegmentIndex, setSelectedSegmentIndex] = useState(1);
  const [selectedEventId, setSelectedEventId] = useState<string | null>('evt_002');
  const [uploadedVideo, setUploadedVideoState] = useState<UploadedVideoMeta | null>(null);

  // Clean up object URL on replace or unmount
  useEffect(() => {
    return () => {
      if (uploadedVideo?.url) {
        URL.revokeObjectURL(uploadedVideo.url);
      }
    };
  }, [uploadedVideo]);

  const setUploadedVideo = useCallback((meta: UploadedVideoMeta | null) => {
    setUploadedVideoState((prev) => {
      if (prev?.url && prev.url !== meta?.url) {
        URL.revokeObjectURL(prev.url);
      }
      return meta;
    });
  }, []);

  const selectSegment = useCallback(
    (index: number) => {
      setSelectedSegmentIndex(index);
      const matchingEvent = visualEvents.find((evt) => evt.linked_segment_index === index);
      setSelectedEventId(matchingEvent ? matchingEvent.id : null);
    },
    [visualEvents]
  );

  const selectEvent = useCallback(
    (eventId: string) => {
      setSelectedEventId(eventId);
      const event = visualEvents.find((evt) => evt.id === eventId);
      if (event && event.linked_segment_index !== null) {
        setSelectedSegmentIndex(event.linked_segment_index);
      }
    },
    [visualEvents]
  );

  const loadAnalysisById = useCallback(async (videoId: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const bundle = await fetchAnalysis(videoId);
      setAnalysis(bundle.result);
      setVisualEvents(bundle.visualEvents);
      const defaultIdx = bundle.result.segments.length > 1 ? 1 : 0;
      setSelectedSegmentIndex(defaultIdx);
      const linked = bundle.visualEvents.find((e) => e.linked_segment_index === defaultIdx);
      setSelectedEventId(linked ? linked.id : null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load analysis data.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  const reloadMockAnalysis = useCallback(async () => {
    await loadAnalysisById(MOCK_ANALYSIS_RESULT.video_id);
  }, [loadAnalysisById]);

  return (
    <AnalysisContext.Provider
      value={{
        analysis,
        visualEvents,
        isLoading,
        error,
        selectedSegmentIndex,
        selectedEventId,
        uploadedVideo,
        selectSegment,
        selectEvent,
        setUploadedVideo,
        reloadMockAnalysis,
        loadAnalysisById,
      }}
    >
      {children}
    </AnalysisContext.Provider>
  );
};

export function useAnalysis(): AnalysisContextValue {
  const ctx = useContext(AnalysisContext);
  if (!ctx) {
    throw new Error('useAnalysis must be used within AnalysisProvider');
  }
  return ctx;
}
