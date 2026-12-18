import React from 'react';
import { AnalysisSegment } from '../../types';
import { formatRange } from '../../utils/formatTimestamp';

interface TranscriptSegmentProps {
  segment: AnalysisSegment;
  index: number;
  isActive: boolean;
  onSelect: (index: number) => void;
}

export const TranscriptSegment: React.FC<TranscriptSegmentProps> = ({
  segment,
  index,
  isActive,
  onSelect,
}) => (
  <button
    type="button"
    onClick={() => onSelect(index)}
    className={`transcript-seg ${isActive ? 'transcript-seg--active' : ''}`}
    aria-pressed={isActive}
  >
    <div className="transcript-seg__meta">
      <span className="mono-time" style={{ color: 'var(--umber)' }}>
        {formatRange(segment.timestamp_start, segment.timestamp_end)}
      </span>
      <div style={{ display: 'flex', gap: '0.3rem', flexWrap: 'wrap' }}>
        {segment.visual_evidence ? (
          <span className="modality-tag modality-tag--visual">
            {segment.uncertainty ? 'Low clarity' : 'Evidence'}
          </span>
        ) : (
          <span className="modality-tag modality-tag--mock">Speech only</span>
        )}
      </div>
    </div>
    <p className="transcript-seg__text">“{segment.original_speech}”</p>
  </button>
);
