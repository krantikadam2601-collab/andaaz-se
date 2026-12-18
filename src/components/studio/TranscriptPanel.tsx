import React from 'react';
import { AnalysisSegment } from '../../types';
import { TranscriptSegment } from './TranscriptSegment';

interface TranscriptPanelProps {
  segments: AnalysisSegment[];
  selectedIndex: number;
  onSelectSegment: (index: number) => void;
}

export const TranscriptPanel: React.FC<TranscriptPanelProps> = ({
  segments,
  selectedIndex,
  onSelectSegment,
}) => (
  <section className="panel" aria-label="Original transcript panel">
    <div className="panel__header">
      <h2 className="panel__title">Original Transcript</h2>
      <span className="modality-tag modality-tag--speech">Verbatim</span>
    </div>
    <div className="panel__body">
      <p style={{ fontSize: '0.8rem', color: 'var(--umber)', marginBottom: '0.75rem' }}>
        Exact spoken words are never rewritten or replaced by visual inference.
      </p>
      <div className="transcript-list">
        {segments.map((seg, idx) => (
          <TranscriptSegment
            key={`${seg.timestamp_start}-${idx}`}
            segment={seg}
            index={idx}
            isActive={idx === selectedIndex}
            onSelect={onSelectSegment}
          />
        ))}
      </div>
    </div>
  </section>
);
