import React, { useRef } from 'react';
import { AnalysisSegment, VisualEventItem } from '../../types';
import { formatTimestamp } from '../../utils/formatTimestamp';

interface TimelineProps {
  duration: number;
  currentTime: number;
  segments: AnalysisSegment[];
  visualEvents: VisualEventItem[];
  selectedSegmentIndex: number;
  selectedEventId: string | null;
  onSeek: (time: number) => void;
  onSelectSegment: (index: number) => void;
  onSelectEvent: (eventId: string) => void;
}

export const Timeline: React.FC<TimelineProps> = ({
  duration,
  currentTime,
  segments,
  visualEvents,
  selectedSegmentIndex,
  selectedEventId,
  onSeek,
  onSelectSegment,
  onSelectEvent,
}) => {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const safeDuration = Math.max(duration, 1);
  const pct = (time: number) => `${Math.max(0, Math.min(100, (time / safeDuration) * 100))}%`;

  const ticks = [0, 0.25, 0.5, 0.75, 1].map((fraction) => safeDuration * fraction);

  const handleTrackClick = (event: React.MouseEvent<HTMLDivElement>) => {
    if (!trackRef.current) return;
    const rect = trackRef.current.getBoundingClientRect();
    const ratio = (event.clientX - rect.left) / rect.width;
    const clamped = Math.max(0, Math.min(1, ratio));
    onSeek(Number((clamped * safeDuration).toFixed(2)));
  };

  return (
    <section className="timeline-card" aria-label="Interactive multimodal timeline">
      <div className="timeline-header">
        <div>
          <h2 className="panel__title" style={{ fontSize: '1.08rem' }}>
            Multimodal Timeline
          </h2>
          <p style={{ fontSize: '0.78rem', color: 'var(--umber)' }}>
            Click a speech bar, visual marker, or anywhere along the track to sync.
          </p>
        </div>

        <div className="timeline-legend">
          <span className="timeline-legend__item">
            <span className="legend-swatch legend-swatch--speech" aria-hidden="true" />
            Speech segments
          </span>
          <span className="timeline-legend__item">
            <span className="legend-swatch legend-swatch--visual" aria-hidden="true" />
            Visual events
          </span>
        </div>
      </div>

      <div
        ref={trackRef}
        className="timeline-track-area"
        onClick={handleTrackClick}
      >
        <div className="timeline-ruler">
          {ticks.map((tick, i) => (
            <span key={i}>{formatTimestamp(tick)}</span>
          ))}
        </div>

        {/* Speech Lane */}
        <div className="timeline-lane">
          <span className="timeline-lane__label">Speech</span>
          {segments.map((seg, idx) => {
            const left = (seg.timestamp_start / safeDuration) * 100;
            const width = Math.max(4, ((seg.timestamp_end - seg.timestamp_start) / safeDuration) * 100);
            const active = idx === selectedSegmentIndex;
            return (
              <button
                key={`seg-${idx}`}
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectSegment(idx);
                }}
                className={`timeline-seg-btn ${active ? 'timeline-seg-btn--active' : ''}`}
                style={{ left: `${left}%`, width: `${width}%` }}
                title={`"${seg.original_speech}" (${formatTimestamp(seg.timestamp_start, true)}–${formatTimestamp(seg.timestamp_end, true)})`}
                aria-label={`Speech segment at ${formatTimestamp(seg.timestamp_start, true)}: ${seg.original_speech}`}
                aria-pressed={active}
              >
                {seg.original_speech}
              </button>
            );
          })}
        </div>

        {/* Visual Events Lane */}
        <div className="timeline-lane">
          <span className="timeline-lane__label">Visual</span>
          {visualEvents.map((evt) => {
            const active = evt.id === selectedEventId;
            return (
              <button
                key={evt.id}
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectEvent(evt.id);
                }}
                className={`timeline-event-btn ${active ? 'timeline-event-btn--active' : ''} ${
                  evt.clarity === 'low_clarity' ? 'timeline-event-btn--uncertain' : ''
                }`}
                style={{ left: pct(evt.timestamp) }}
                title={`${evt.detected_action} (${formatTimestamp(evt.timestamp, true)})`}
                aria-label={`Visual event at ${formatTimestamp(evt.timestamp, true)}: ${evt.detected_action}`}
                aria-pressed={active}
              />
            );
          })}
        </div>

        {/* Playhead */}
        <div
          className="timeline-playhead"
          style={{ left: pct(currentTime) }}
          aria-hidden="true"
        />
      </div>
    </section>
  );
};
