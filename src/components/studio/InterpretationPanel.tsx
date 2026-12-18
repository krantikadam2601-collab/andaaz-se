import React from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import { AnalysisSegment } from '../../types';
import { formatTimestamp } from '../../utils/formatTimestamp';

interface InterpretationPanelProps {
  segment: AnalysisSegment | null;
}

export const InterpretationPanel: React.FC<InterpretationPanelProps> = ({ segment }) => {
  if (!segment) {
    return (
      <section className="panel" aria-label="Context interpretation panel">
        <div className="panel__header">
          <h2 className="panel__title">Context Interpretation</h2>
          <span className="modality-tag modality-tag--inferred">Aligned</span>
        </div>
        <div className="panel__body">
          <p style={{ color: 'var(--umber)' }}>
            Select a transcript segment or visual event to inspect the contextual alignment.
          </p>
        </div>
      </section>
    );
  }

  const confidenceLabel =
    segment.confidence !== null
      ? `${Math.round(segment.confidence * 100)}%`
      : 'Not provided (null)';

  return (
    <section className="panel" aria-label="Context interpretation panel">
      <div className="panel__header">
        <h2 className="panel__title">Context Interpretation</h2>
        <span
          className={`modality-tag ${
            segment.uncertainty ? 'modality-tag--uncertain' : 'modality-tag--inferred'
          }`}
        >
          {segment.uncertainty ? 'Uncertainty noted' : 'Cross-modal'}
        </span>
      </div>

      <div className="panel__body">
        <div className="interp-block interp-block--speech">
          <div className="interp-block__label">1. Original Speech (Preserved verbatim)</div>
          <p className="interp-block__quote">“{segment.original_speech}”</p>
        </div>

        <div className="interp-block interp-block--visual">
          <div className="interp-block__label">2. Relevant Visual Evidence</div>
          {segment.visual_evidence ? (
            <p style={{ fontSize: '0.92rem' }}>
              {segment.detected_action ?? 'Observed action not specified'}
              {segment.referenced_object ? ` — Object: ${segment.referenced_object}` : ''}{' '}
              <span className="mono-time" style={{ color: 'var(--umber)' }}>
                ({formatTimestamp(segment.visual_evidence.timestamp, true)}, {segment.visual_evidence.frame_reference})
              </span>
            </p>
          ) : (
            <p style={{ fontSize: '0.92rem', color: 'var(--umber)' }}>
              No visual evidence attached for this segment.
            </p>
          )}
        </div>

        <div className="interp-block interp-block--inferred">
          <div className="interp-block__label">3. Enriched Interpretation (Inferred)</div>
          {segment.enriched_interpretation ? (
            <p className="interp-block__quote">{segment.enriched_interpretation}</p>
          ) : (
            <p style={{ fontSize: '0.92rem', color: 'var(--umber)' }}>
              Withheld — insufficient visual evidence to enrich this spoken segment without guessing.
            </p>
          )}
        </div>

        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'space-between',
            gap: '0.6rem',
            padding: '0.65rem 0.85rem',
            background: 'var(--ivory)',
            border: '1px solid var(--border-ink)',
            borderRadius: 'var(--radius-xs)',
            fontSize: '0.84rem',
            marginBottom: segment.uncertainty ? '0.75rem' : 0,
          }}
        >
          <span>
            <strong>Confidence:</strong>{' '}
            <span className="mono-time">{confidenceLabel}</span>
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', color: 'var(--olive-deep)' }}>
            {segment.uncertainty ? (
              <>
                <AlertTriangle size={15} color="#C98D2B" aria-hidden="true" />
                Review advised
              </>
            ) : (
              <>
                <CheckCircle2 size={15} color="#4B5C3E" aria-hidden="true" />
                Evidence distinct from speech
              </>
            )}
          </span>
        </div>

        {segment.uncertainty && (
          <div className="interp-block interp-block--uncertain" role="note">
            <div className="interp-block__label" style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', color: '#6B460D' }}>
              <AlertTriangle size={13} aria-hidden="true" />
              Uncertainty
            </div>
            <p style={{ fontSize: '0.88rem', color: '#5A3B09' }}>{segment.uncertainty}</p>
          </div>
        )}
      </div>
    </section>
  );
};
