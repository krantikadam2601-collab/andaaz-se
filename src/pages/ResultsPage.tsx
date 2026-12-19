import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowUpRight,
  Check,
  Copy,
  Download,
} from 'lucide-react';
import { EmptyState } from '../components/ui/EmptyState';
import { Button } from '../components/ui/Button';
import { useAnalysis } from '../hooks/useAnalysis';
import { formatRange, formatTimestamp } from '../utils/formatTimestamp';

type FilterMode = 'all' | 'with_evidence' | 'uncertain';

export const ResultsPage: React.FC = () => {
  const navigate = useNavigate();
  const { analysis, selectSegment } = useAnalysis();
  const [filter, setFilter] = useState<FilterMode>('all');
  const [copied, setCopied] = useState(false);

  const summary = useMemo(() => {
    const total = analysis.segments.length;
    const withEvidence = analysis.segments.filter((s) => s.visual_evidence !== null).length;
    const uncertainCount = analysis.segments.filter(
      (s) => s.uncertainty !== null || s.visual_evidence === null
    ).length;
    const withObject = analysis.segments.filter((s) => s.referenced_object !== null).length;
    return { total, withEvidence, uncertainCount, withObject };
  }, [analysis.segments]);

  const filteredSegments = useMemo(() => {
    return analysis.segments
      .map((segment, index) => ({ segment, index }))
      .filter(({ segment }) => {
        if (filter === 'with_evidence') return segment.visual_evidence !== null;
        if (filter === 'uncertain') {
          return segment.uncertainty !== null || segment.visual_evidence === null;
        }
        return true;
      });
  }, [analysis.segments, filter]);

  const handleCopyTranscript = async () => {
    const lines = analysis.segments.map((seg) => {
      const range = formatRange(seg.timestamp_start, seg.timestamp_end);
      return `[${range}]\nOriginal speech: "${seg.original_speech}"\nEnriched interpretation: ${
        seg.enriched_interpretation ?? 'Not available (insufficient visual evidence)'
      }`;
    });
    const text = `Andaaz Se — Analysis (${analysis.video_id})\n\n${lines.join('\n\n')}`;
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  const handleExportJson = () => {
    const payload = {
      video_id: analysis.video_id,
      status: analysis.status,
      segments: analysis.segments,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${analysis.video_id}_andaaz_se_results.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const handleJumpToStudio = (segmentIndex: number) => {
    selectSegment(segmentIndex);
    navigate('/studio');
  };

  return (
    <>
      <div className="page-header">
        <div className="container page-header__inner">
          <div>
            <p className="eyebrow">Step 03 · Structured Output</p>
            <h1 className="page-header__title">Analysis Results</h1>
            <p className="page-header__subtitle">
              Structured multimodal record for{' '}
              <span className="mono-time">{analysis.video_id}</span>. Verbatim speech, observed
              visual evidence, and inferred context remain strictly separated.
            </p>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem' }}>
            <Button variant="secondary" size="sm" onClick={() => void handleCopyTranscript()}>
              {copied ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />}
              {copied ? 'Copied' : 'Copy transcript'}
            </Button>
            <Button variant="dark" size="sm" onClick={handleExportJson}>
              <Download size={15} aria-hidden="true" />
              Export JSON
            </Button>
          </div>
        </div>
      </div>

      <div className="container" style={{ padding: 'var(--space-6) var(--space-5) var(--space-8)' }}>
        {/* Summary derived strictly from structured results */}
        <section className="results-summary" aria-label="Analysis summary">
          <div className="stat-card">
            <div className="stat-card__label">Pipeline status</div>
            <div className="stat-card__value" style={{ textTransform: 'capitalize' }}>
              {analysis.status}
            </div>
            <div className="stat-card__note">
              Source: {analysis.source === 'backend' ? 'Backend API' : 'Mock adapter'}
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-card__label">Total segments</div>
            <div className="stat-card__value">{summary.total}</div>
            <div className="stat-card__note">Original speech preserved verbatim</div>
          </div>
          <div className="stat-card">
            <div className="stat-card__label">With visual evidence</div>
            <div className="stat-card__value">{summary.withEvidence}</div>
            <div className="stat-card__note">{summary.withObject} with confirmed object</div>
          </div>
          <div className="stat-card">
            <div className="stat-card__label">Uncertainty / gaps</div>
            <div className="stat-card__value">{summary.uncertainCount}</div>
            <div className="stat-card__note">Flagged honestly without guessing</div>
          </div>
        </section>

        <div className="results-toolbar">
          <div className="filter-pills" role="group" aria-label="Filter segments">
            <button
              type="button"
              className={`filter-pill ${filter === 'all' ? 'filter-pill--active' : ''}`}
              onClick={() => setFilter('all')}
            >
              All ({summary.total})
            </button>
            <button
              type="button"
              className={`filter-pill ${filter === 'with_evidence' ? 'filter-pill--active' : ''}`}
              onClick={() => setFilter('with_evidence')}
            >
              With visual evidence ({summary.withEvidence})
            </button>
            <button
              type="button"
              className={`filter-pill ${filter === 'uncertain' ? 'filter-pill--active' : ''}`}
              onClick={() => setFilter('uncertain')}
            >
              Uncertainty / no evidence ({summary.uncertainCount})
            </button>
          </div>
          <span className="editorial-note">
            Shared JSON contract · v1
          </span>
        </div>

        {filteredSegments.length === 0 ? (
          <EmptyState
            title="No matching segments"
            description="Adjust the filter above to view other analysed segments."
          />
        ) : (
          <div className="results-list">
            {filteredSegments.map(({ segment, index }) => (
              <article key={`${segment.timestamp_start}-${index}`} className="result-card">
                <header className="result-card__head">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.7rem', flexWrap: 'wrap' }}>
                    <span className="mono-time" style={{ fontWeight: 700 }}>
                      Segment 0{index + 1} · {formatRange(segment.timestamp_start, segment.timestamp_end)}
                    </span>
                    {segment.visual_evidence ? (
                      <span className="modality-tag modality-tag--visual">
                        Frame: {segment.visual_evidence.frame_reference} ({formatTimestamp(segment.visual_evidence.timestamp, true)})
                      </span>
                    ) : (
                      <span className="modality-tag modality-tag--mock">No visual evidence</span>
                    )}
                    {segment.uncertainty && (
                      <span className="modality-tag modality-tag--uncertain">Uncertain</span>
                    )}
                  </div>

                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleJumpToStudio(index)}
                  >
                    Inspect in Studio
                    <ArrowUpRight size={14} aria-hidden="true" />
                  </Button>
                </header>

                <div className="result-card__body">
                  <div className="result-field result-field--speech">
                    <span className="result-field__label">1. Original Speech</span>
                    <p className="result-field__value">“{segment.original_speech}”</p>
                  </div>

                  <div className="result-field result-field--visual">
                    <span className="result-field__label">2. Detected Action &amp; Object</span>
                    <p style={{ fontSize: '0.94rem', color: 'var(--chocolate)' }}>
                      <strong>Action:</strong>{' '}
                      {segment.detected_action ?? 'Not detected'}
                    </p>
                    <p style={{ fontSize: '0.9rem', color: 'var(--cocoa)' }}>
                      <strong>Object:</strong>{' '}
                      {segment.referenced_object ?? 'Not confirmed'}
                    </p>
                  </div>

                  <div className="result-field result-field--inferred">
                    <span className="result-field__label">3. Enriched Interpretation</span>
                    <p className="result-field__value">
                      {segment.enriched_interpretation ??
                        'Withheld — insufficient visual evidence.'}
                    </p>
                  </div>
                </div>

                <footer className="result-card__foot">
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1.25rem' }}>
                    <span>
                      <strong>Confidence:</strong>{' '}
                      <span className="mono-time">
                        {segment.confidence !== null
                          ? `${Math.round(segment.confidence * 100)}%`
                          : 'null (not provided)'}
                      </span>
                    </span>
                    <span>
                      <strong>Visual evidence:</strong>{' '}
                      {segment.visual_evidence
                        ? `${segment.visual_evidence.frame_reference} at ${formatTimestamp(segment.visual_evidence.timestamp, true)}`
                        : 'None available'}
                    </span>
                  </div>

                  {segment.uncertainty ? (
                    <div
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.4rem',
                        color: '#6B460D',
                        fontWeight: 500,
                      }}
                    >
                      <AlertTriangle size={15} color="#C98D2B" aria-hidden="true" />
                      <span>{segment.uncertainty}</span>
                    </div>
                  ) : (
                    <span style={{ color: 'var(--umber)' }}>Uncertainty: null</span>
                  )}
                </footer>
              </article>
            ))}
          </div>
        )}
      </div>
    </>
  );
};
