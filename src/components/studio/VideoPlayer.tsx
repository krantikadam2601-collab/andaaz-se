import React from 'react';
import { Pause, Play, RotateCcw } from 'lucide-react';
import { formatTimestamp } from '../../utils/formatTimestamp';
import { FrameIllustration } from '../illustrations/Illustrations';

interface VideoPlayerProps {
  videoRef: React.RefObject<HTMLVideoElement>;
  src: string | null;
  title: string;
  isPlaying: boolean;
  currentTime: number;
  duration: number;
  playbackRate: number;
  activeSpeech: string | null;
  activeFrameRef: string | null;
  onTogglePlay: () => void;
  onSeek: (time: number) => void;
  onPlaybackRateChange: (rate: number) => void;
  onTimeUpdate: () => void;
  onLoadedMetadata: () => void;
  onEnded: () => void;
}

export const VideoPlayer: React.FC<VideoPlayerProps> = ({
  videoRef,
  src,
  title,
  isPlaying,
  currentTime,
  duration,
  playbackRate,
  activeSpeech,
  activeFrameRef,
  onTogglePlay,
  onSeek,
  onPlaybackRateChange,
  onTimeUpdate,
  onLoadedMetadata,
  onEnded,
}) => (
  <div className="player-card">
    <div className="player-stage">
      {src ? (
        <video
          ref={videoRef}
          src={src}
          onTimeUpdate={onTimeUpdate}
          onLoadedMetadata={onLoadedMetadata}
          onEnded={onEnded}
          playsInline
          aria-label={title}
        />
      ) : (
        <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#EFE7D8' }}>
          <div style={{ width: '100%', maxWidth: 680 }}>
            <FrameIllustration
              frameRef={activeFrameRef}
              caption={`Illustrative frame preview for ${title}`}
            />
          </div>
        </div>
      )}

      <div className="player-stage__overlay-badge">
        <span
          style={{
            width: 8,
            height: 8,
            borderRadius: '50%',
            background: src ? '#738364' : '#C98D2B',
            display: 'inline-block',
          }}
        />
        {src ? 'Local video attached' : 'Illustrative mock playback'}
      </div>

      {activeSpeech && (
        <div className="player-stage__caption" aria-live="polite">
          “{activeSpeech}”
        </div>
      )}
    </div>

    <div className="player-controls">
      <button
        type="button"
        className="player-btn"
        onClick={onTogglePlay}
        aria-label={isPlaying ? 'Pause video' : 'Play video'}
      >
        {isPlaying ? <Pause size={17} aria-hidden="true" /> : <Play size={17} aria-hidden="true" />}
      </button>

      <button
        type="button"
        className="player-btn"
        onClick={() => onSeek(0)}
        aria-label="Restart from beginning"
      >
        <RotateCcw size={15} aria-hidden="true" />
      </button>

      <span className="mono-time" style={{ minWidth: 94 }}>
        {formatTimestamp(currentTime, true)} / {formatTimestamp(duration)}
      </span>

      <input
        type="range"
        className="player-scrubber"
        min={0}
        max={duration || 1}
        step={0.1}
        value={Math.min(currentTime, duration || 1)}
        onChange={(e) => onSeek(Number(e.target.value))}
        aria-label="Seek video timeline"
      />

      <select
        className="player-speed"
        value={playbackRate}
        onChange={(e) => onPlaybackRateChange(Number(e.target.value))}
        aria-label="Playback speed"
      >
        <option value={0.5}>0.5×</option>
        <option value={0.75}>0.75×</option>
        <option value={1}>1×</option>
        <option value={1.25}>1.25×</option>
        <option value={1.5}>1.5×</option>
        <option value={2}>2×</option>
      </select>
    </div>
  </div>
);
