import React from 'react';
import { AnalysisSegment, VisualEventItem } from '../../types';
import { formatTimestamp } from '../../utils/formatTimestamp';
import { FrameIllustration } from '../illustrations/Illustrations';

interface VisualEvidencePanelProps {
  segment: AnalysisSegment | null;
  visualEvents: VisualEventItem[];
  selectedEventId: string | null;
  onSelectEvent: (eventId: string) => void;
}

export const VisualEvidencePanel: React.FC<VisualEvidencePanelProps> = ({
  segment,
  visualEvents,
  selectedEventId,
  onSelectEvent,
}) => {
  const activeEvent = visualEvents.find((evt) => evt.id === selectedEventId) ?? null;
  const frameRef = activeEvent?.frame_reference ?? segment?.visual_evidence?.frame_reference ?? null;
  const evidenceTs = activeEvent?.timestamp ?? segment?.visual_evidence?.timestamp ?? null;

  return (
    <section className="panel" aria-label="Visual understanding panel">
      <div className="panel__header">
        <h2 className="panel__title">Visual Understanding</h2>
        <span className="modality-tag modality-tag--visual">Observed</span>
      </div>

      <div className="panel__body">
        <div className="evidence-frame">
          <FrameIllustration
            frameRef={frameRef}
            caption={segment?.detected_action ?? 'Visual observation frame'}
          />
        </div>

        <dl className="evidence-dl">
          <div className="evidence-row">
            <dt>Detected action</dt>
            <dd>
              {activeEvent?.detected_action ??
                segment?.detected_action ??
                'No visual action detected for this segment.'}
            </dd>
          </div>
          <div className="evidence-row">
            <dt>Referenced object</dt>
            <dd>
              {activeEvent?.referenced_object ??
                segment?.referenced_object ??
                'Not confirmed from visual evidence'}
            </dd>
          </div>
          <div className="evidence-row">
            <dt>Visual observation</dt>
            <dd>
              {activeEvent?.observation ??
                (segment?.visual_evidence
                  ? 'Sampled frame attached.'
                  : 'No visual frame attached to this speech segment.')}
            </dd>
          </div>
          <div className="evidence-row">
            <dt>Evidence timestamp &amp; frame ref</dt>
            <dd className="mono-time">
              {evidenceTs !== null
                ? `${formatTimestamp(evidenceTs, true)} · ${frameRef ?? '—'}`
                : 'None'}
            </dd>
          </div>
        </dl>

        <div style={{ marginTop: '0.9rem' }}>
          <p style={{ fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.1em', textTransform: 'uppercase', color: 'var(--umber)' }}>
            All visual events
          </p>
          <div className="event-chip-list">
            {visualEvents.map((evt) => (
              <button
                key={evt.id}
                type="button"
                onClick={() => onSelectEvent(evt.id)}
                className={`event-chip ${evt.id === selectedEventId ? 'event-chip--active' : ''}`}
                aria-pressed={evt.id === selectedEventId}
              >
                <span className="mono-time">{formatTimestamp(evt.timestamp, true)}</span>{' '}
                · {evt.referenced_object ?? 'Unclear object'}
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};
