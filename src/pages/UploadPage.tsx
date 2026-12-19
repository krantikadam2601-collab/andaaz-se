import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Info,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { VideoPreview } from '../components/upload/VideoPreview';
import { VideoUploader } from '../components/upload/VideoUploader';
import { Button } from '../components/ui/Button';
import { useAnalysis } from '../hooks/useAnalysis';
import { IS_MOCK_MODE } from '../services/api';
import { uploadVideo } from '../services/uploadService';

type UploadStage = 'idle' | 'ready' | 'uploading' | 'processing' | 'done' | 'error';

export const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const { setUploadedVideo, loadAnalysisById } = useAnalysis();
  const abortRef = useRef<AbortController | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [duration, setDuration] = useState<number | null>(null);
  const [stage, setStage] = useState<UploadStage>('idle');
  const [progress, setProgress] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const handleFileSelected = (selected: File) => {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    const url = URL.createObjectURL(selected);
    setFile(selected);
    setPreviewUrl(url);
    setDuration(null);
    setStage('ready');
    setProgress(0);
    setNotice(null);
    setErrorMsg(null);
  };

  const handleReset = () => {
    abortRef.current?.abort();
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    setFile(null);
    setPreviewUrl(null);
    setDuration(null);
    setStage('idle');
    setProgress(0);
    setNotice(null);
    setErrorMsg(null);
    setUploadedVideo(null);
  };

  const handleStartProcessing = async () => {
    if (!file || !previewUrl) return;
    setErrorMsg(null);
    setNotice(null);
    setStage('uploading');
    setProgress(8);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const uploadRes = await uploadVideo(file, (pct) => setProgress(pct), controller.signal);
      if (controller.signal.aborted) return;

      setStage('processing');
      await new Promise((resolve) => setTimeout(resolve, 650));

      // Hand off a fresh object URL to the global analysis state so Context Studio can play the clip
      const studioUrl = URL.createObjectURL(file);
      setUploadedVideo({
        url: studioUrl,
        name: file.name,
        size: file.size,
        duration,
        videoId: uploadRes.video_id,
      });

      await loadAnalysisById(uploadRes.video_id);
      setStage('done');
      setNotice(uploadRes.notice);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        setStage('ready');
        setProgress(0);
        setNotice('Processing cancelled. Your local preview is still ready.');
        return;
      }
      setStage('error');
      setErrorMsg(err instanceof Error ? err.message : 'Something went wrong during processing.');
    }
  };

  const stepState = (step: 'validate' | 'upload' | 'align' | 'ready') => {
    if (step === 'validate') {
      return file ? 'is-done' : '';
    }
    if (step === 'upload') {
      if (stage === 'uploading') return 'is-active';
      if (stage === 'processing' || stage === 'done') return 'is-done';
      return '';
    }
    if (step === 'align') {
      if (stage === 'processing') return 'is-active';
      if (stage === 'done') return 'is-done';
      return '';
    }
    return stage === 'done' ? 'is-done' : '';
  };

  return (
    <>
      <div className="page-header">
        <div className="container page-header__inner">
          <div>
            <p className="eyebrow">Step 01 · Video Intake</p>
            <h1 className="page-header__title">Upload &amp; preview a video</h1>
            <p className="page-header__subtitle">
              Select a local clip to inspect it immediately in the browser, then open it inside the
              Context Studio.
            </p>
          </div>
          <span className="modality-tag modality-tag--mock">
            {IS_MOCK_MODE ? 'Mock Processing Mode' : 'Live Backend Configured'}
          </span>
        </div>
      </div>

      <div className="container upload-layout">
        <div style={{ display: 'grid', gap: '1.25rem' }}>
          {!file || !previewUrl ? (
            <VideoUploader onFileSelected={handleFileSelected} />
          ) : (
            <>
              <VideoPreview
                src={previewUrl}
                fileName={file.name}
                fileSize={file.size}
                duration={duration}
                onDurationLoaded={setDuration}
                onReset={handleReset}
                disabled={stage === 'uploading' || stage === 'processing'}
              />

              <div className="paper-panel" style={{ padding: '1.25rem', display: 'grid', gap: '1rem' }}>
                {(stage === 'uploading' || stage === 'processing' || stage === 'done') && (
                  <div style={{ display: 'grid', gap: '0.45rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.86rem', fontWeight: 600 }}>
                      <span>
                        {stage === 'uploading' &&
                          (IS_MOCK_MODE ? 'Simulating upload progression…' : 'Uploading to backend…')}
                        {stage === 'processing' &&
                          (IS_MOCK_MODE
                            ? 'Loading mock multimodal alignment…'
                            : 'Running FFmpeg & analysis pipeline…')}
                        {stage === 'done' &&
                          (IS_MOCK_MODE
                            ? 'Mock preview workflow ready'
                            : 'Analysis ready in Context Studio')}
                      </span>
                      <span className="mono-time">{progress}%</span>
                    </div>
                    <div className="progress-bar" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
                      <div className="progress-bar__fill" style={{ width: `${progress}%` }} />
                    </div>
                  </div>
                )}

                {errorMsg && (
                  <div className="alert alert--error" role="alert">
                    <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                    <span>{errorMsg}</span>
                  </div>
                )}

                {notice && (
                  <div className="alert alert--warn" role="status">
                    <Info size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                    <span>{notice}</span>
                  </div>
                )}

                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem' }}>
                  {stage !== 'done' && (
                    <Button
                      variant="primary"
                      size="md"
                      onClick={() => void handleStartProcessing()}
                      disabled={stage === 'uploading' || stage === 'processing'}
                    >
                      <Sparkles size={16} aria-hidden="true" />
                      {IS_MOCK_MODE ? 'Run mock analysis & preview' : 'Upload & analyse video'}
                    </Button>
                  )}

                  {(stage === 'uploading' || stage === 'processing') && (
                    <Button variant="secondary" size="md" onClick={() => abortRef.current?.abort()}>
                      <XCircle size={16} aria-hidden="true" />
                      Cancel
                    </Button>
                  )}

                  {stage === 'done' && (
                    <Button variant="dark" size="md" onClick={() => navigate('/studio')}>
                      Open in Context Studio
                      <ArrowRight size={16} aria-hidden="true" />
                    </Button>
                  )}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Right info column */}
        <aside style={{ display: 'grid', gap: '1.25rem' }}>
          <div className="paper-panel" style={{ padding: '1.4rem', display: 'grid', gap: '1rem' }}>
            <h2 style={{ fontSize: '1.25rem' }}>Processing status</h2>
            <ul className="pipeline-steps">
              <li className={stepState('validate')}>
                <CheckCircle2 size={18} color={file ? '#4B5C3E' : '#9E8C7D'} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                <div>
                  <strong>1. File validation &amp; local preview</strong>
                  <div style={{ fontSize: '0.82rem', color: 'var(--umber)' }}>
                    Format (MP4, WebM, MOV) and 200 MB limit checked in-browser.
                  </div>
                </div>
              </li>
              <li className={stepState('upload')}>
                <Clock size={18} color={stage === 'uploading' ? '#BA5836' : '#6A5244'} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                <div>
                  <strong>2. Upload handoff</strong>
                  <div style={{ fontSize: '0.82rem', color: 'var(--umber)' }}>
                    {IS_MOCK_MODE
                      ? 'Mock step — no video leaves your device yet.'
                      : 'Sends video to VITE_API_BASE_URL.'}
                  </div>
                </div>
              </li>
              <li className={stepState('align')}>
                <Sparkles size={18} color={stage === 'processing' ? '#BA5836' : '#6A5244'} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                <div>
                  <strong>3. Speech &amp; visual alignment</strong>
                  <div style={{ fontSize: '0.82rem', color: 'var(--umber)' }}>
                    {IS_MOCK_MODE
                      ? 'Populates agreed mock JSON segments for Studio testing.'
                      : 'FastAPI extracts audio (FFmpeg) and samples frames (OpenCV).'}
                  </div>
                </div>
              </li>
            </ul>
          </div>

          <div className="alert alert--info">
            <Info size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
            <div>
              <strong>No backend required yet.</strong> You can also jump straight into the{' '}
              <button
                type="button"
                onClick={() => navigate('/studio')}
                style={{
                  background: 'none',
                  border: 'none',
                  padding: 0,
                  color: 'var(--olive-deep)',
                  fontWeight: 700,
                  textDecoration: 'underline',
                }}
              >
                Context Studio demo
              </button>{' '}
              using our pre-loaded mock cooking clip.
            </div>
          </div>
        </aside>
      </div>
    </>
  );
};
