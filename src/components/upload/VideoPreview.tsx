import React from 'react';
import { RotateCcw } from 'lucide-react';
import { formatFileSize, formatTimestamp } from '../../utils/formatTimestamp';
import { Button } from '../ui/Button';

interface VideoPreviewProps {
  src: string;
  fileName: string;
  fileSize: number;
  duration: number | null;
  onDurationLoaded: (duration: number) => void;
  onReset: () => void;
  disabled?: boolean;
}

export const VideoPreview: React.FC<VideoPreviewProps> = ({
  src,
  fileName,
  fileSize,
  duration,
  onDurationLoaded,
  onReset,
  disabled,
}) => (
  <div className="video-preview-card">
    <video
      src={src}
      controls
      preload="metadata"
      aria-label={`Local preview of ${fileName}`}
      onLoadedMetadata={(e) => {
        const d = e.currentTarget.duration;
        if (Number.isFinite(d) && d > 0) {
          onDurationLoaded(d);
        }
      }}
    />
    <div className="video-preview-card__body">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
        <span className="modality-tag modality-tag--visual">Local Browser Preview</span>
        <Button variant="secondary" size="sm" onClick={onReset} disabled={disabled}>
          <RotateCcw size={14} aria-hidden="true" />
          Remove &amp; reset
        </Button>
      </div>

      <dl className="file-meta-grid" style={{ margin: 0 }}>
        <div>
          <dt className="file-meta__label">File name</dt>
          <dd className="file-meta__value" style={{ margin: '0.15rem 0 0' }}>{fileName}</dd>
        </div>
        <div>
          <dt className="file-meta__label">File size</dt>
          <dd className="file-meta__value" style={{ margin: '0.15rem 0 0' }}>{formatFileSize(fileSize)}</dd>
        </div>
        <div>
          <dt className="file-meta__label">Duration</dt>
          <dd className="file-meta__value mono-time" style={{ margin: '0.15rem 0 0' }}>
            {duration !== null ? formatTimestamp(duration, true) : 'Reading…'}
          </dd>
        </div>
      </dl>
    </div>
  </div>
);
