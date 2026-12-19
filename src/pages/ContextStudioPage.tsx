import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Info, Upload } from 'lucide-react';
import { InterpretationPanel } from '../components/studio/InterpretationPanel';
import { Timeline } from '../components/studio/Timeline';
import { TranscriptPanel } from '../components/studio/TranscriptPanel';
import { VideoPlayer } from '../components/studio/VideoPlayer';
import { VisualEvidencePanel } from '../components/studio/VisualEvidencePanel';
import { EmptyState } from '../components/ui/EmptyState';
import { LoadingState } from '../components/ui/LoadingState';
import { useAnalysis } from '../hooks/useAnalysis';
import { useVideo } from '../hooks/useVideo';

export const ContextStudioPage: React.FC = () => {
  const {
    analysis,
    visualEvents,
    isLoading,
    error,
    selectedSegmentIndex,
    selectedEventId,
    uploadedVideo,
    selectSegment,
    selectEvent,
    reloadMockAnalysis,
  } = useAnalysis();

  const fallbackDuration = uploadedVideo?.duration ?? analysis.duration ?? 50;
  const video = useVideo({
    fallbackDuration,
    src: uploadedVideo?.url ?? null,
  });

  // Sync video seek when selection changes from Results page or initial load
  const selectedSegment = analysis.segments[selectedSegmentIndex] ?? null;

  useEffect(() => {
    if (selectedSegment) {
      video.seek(selectedSegment.timestamp_start);
    }
    // Intentionally run only when user selects a different segment index
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedSegmentIndex]);

  const handleSelectSegment = (index: number) => {
    selectSegment(index);
    const seg = analysis.segments[index];
    if (seg) {
      video.seek(seg.timestamp_start);
    }
  };

  const handleSelectEvent = (eventId: string) => {
    selectEvent(eventId);
    const evt = visualEvents.find((item) => item.id === eventId);
    if (evt) {
      video.seek(evt.timestamp);
    }
  };

  // Highlight active caption based on current playhead position
  const playingSegment = analysis.segments.find(
    (seg) => video.currentTime >= seg.timestamp_start && video.currentTime <= seg.timestamp_end
  );
  const activeCaption = playingSegment?.original_speech ?? selectedSegment?.original_speech ?? null;
  const activeFrameRef =
    playingSegment?.visual_evidence?.frame_reference ??
    selectedSegment?.visual_evidence?.frame_reference ??
    null;

  return (
    <>
      <div className="page-header">
        <div className="container page-header__inner">
          <div>
            <p className="eyebrow">Step 02 · Multimodal Workspace</p>
            <h1 className="page-header__title">Context Studio</h1>
            <p className="page-header__subtitle">
              {uploadedVideo
                ? `Previewing local clip: ${uploadedVideo.name}`
                : analysis.title ?? 'Cardamom Sugar Mixture — Kitchen Demonstration'}
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
            <Link to="/upload" className="btn btn--secondary btn--sm">
              <Upload size={15} aria-hidden="true" />
              {uploadedVideo ? 'Change video' : 'Upload your video'}
            </Link>
            <Link to="/results" className="btn btn--dark btn--sm">
              View structured results
              <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>

      <div className="container studio-shell">
        <div className="studio-notice" role="status">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Info size={16} color="#963F22" aria-hidden="true" />
            <span>
              <strong>
                {analysis.source === 'backend' ? 'Live backend data' : 'Mock analysis mode'}:
              </strong>{' '}
              {analysis.source === 'backend'
                ? 'Showing structured segments from the configured FastAPI pipeline.'
                : 'Showing realistic mock segments following the shared JSON output contract until the backend pipeline is connected.'}
            </span>
          </div>
          <span className="mono-time">video_id: {analysis.video_id}</span>
        </div>

        {isLoading ? (
          <LoadingState />
        ) : error ? (
          <EmptyState
            title="Could not load analysis results"
            description={error}
            action={
              <button
                type="button"
                className="btn btn--primary btn--sm"
                onClick={() => void reloadMockAnalysis()}
              >
                Load mock demo data
              </button>
            }
          />
        ) : analysis.segments.length === 0 ? (
          <EmptyState
            title="No segments available yet"
            description="Upload a video or reload the mock sample to explore multimodal alignment."
            action={
              <button
                type="button"
                className="btn btn--primary btn--sm"
                onClick={() => void reloadMockAnalysis()}
              >
                Load mock sample
              </button>
            }
          />
        ) : (
          <>
            <div className="studio-main-grid">
              <div className="studio-left">
                <VideoPlayer
                  videoRef={video.videoRef}
                  src={uploadedVideo?.url ?? null}
                  title={uploadedVideo?.name ?? analysis.title ?? 'Context Studio preview'}
                  isPlaying={video.isPlaying}
                  currentTime={video.currentTime}
                  duration={video.duration}
                  playbackRate={video.playbackRate}
                  activeSpeech={activeCaption}
                  activeFrameRef={activeFrameRef}
                  onTogglePlay={video.togglePlay}
                  onSeek={video.seek}
                  onPlaybackRateChange={video.setPlaybackRate}
                  onTimeUpdate={video.handleTimeUpdate}
                  onLoadedMetadata={video.handleLoadedMetadata}
                  onEnded={video.handleEnded}
                />

                <Timeline
                  duration={video.duration}
                  currentTime={video.currentTime}
                  segments={analysis.segments}
                  visualEvents={visualEvents}
                  selectedSegmentIndex={selectedSegmentIndex}
                  selectedEventId={selectedEventId}
                  onSeek={video.seek}
                  onSelectSegment={handleSelectSegment}
                  onSelectEvent={handleSelectEvent}
                />
              </div>

              <div className="studio-right">
                <TranscriptPanel
                  segments={analysis.segments}
                  selectedIndex={selectedSegmentIndex}
                  onSelectSegment={handleSelectSegment}
                />
              </div>
            </div>

            <div className="studio-lower-grid">
              <VisualEvidencePanel
                segment={selectedSegment}
                visualEvents={visualEvents}
                selectedEventId={selectedEventId}
                onSelectEvent={handleSelectEvent}
              />

              <InterpretationPanel segment={selectedSegment} />
            </div>
          </>
        )}
      </div>
    </>
  );
};
