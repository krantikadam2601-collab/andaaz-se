import { AnalysisResult } from '../types';
import { MOCK_SEGMENTS } from './mockTranscript';

export const MOCK_ANALYSIS_RESULT: AnalysisResult = {
  video_id: 'video_001',
  status: 'completed',
  title: 'Cardamom Sugar Mixture — Kitchen Demonstration',
  duration: 50,
  source: 'mock',
  segments: MOCK_SEGMENTS,
  error_message: null,
};
