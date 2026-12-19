import React, { useRef, useState } from 'react';
import { FolderOpen, AlertCircle } from 'lucide-react';
import { UploadKitchenArt } from '../illustrations/Illustrations';
import { Button } from '../ui/Button';
import { validateVideoFile } from '../../services/uploadService';

interface VideoUploaderProps {
  onFileSelected: (file: File) => void;
  disabled?: boolean;
}

export const VideoUploader: React.FC<VideoUploaderProps> = ({ onFileSelected, disabled }) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFile = (file: File | undefined) => {
    if (!file) return;
    const validationError = validateVideoFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }
    setError(null);
    onFileSelected(file);
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    if (disabled) return;
    handleFile(event.dataTransfer.files?.[0]);
  };

  return (
    <div style={{ display: 'grid', gap: '0.85rem' }}>
      <div
        role="button"
        tabIndex={0}
        aria-label="Upload a video by dragging and dropping or pressing Enter to browse files"
        className={`dropzone ${isDragging ? 'dropzone--active' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => !disabled && inputRef.current?.click()}
        onKeyDown={(e) => {
          if ((e.key === 'Enter' || e.key === ' ') && !disabled) {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
      >
        <UploadKitchenArt className="dropzone__art" />
        <div>
          <h2 className="dropzone__title">Drop your demonstration video here</h2>
          <p className="dropzone__hint" style={{ marginTop: '0.35rem' }}>
            Preview plays directly in your browser. Supported formats: MP4, WebM, MOV up to 200 MB.
          </p>
        </div>

        <Button
          variant="primary"
          size="md"
          disabled={disabled}
          onClick={(e) => {
            e.stopPropagation();
            inputRef.current?.click();
          }}
        >
          <FolderOpen size={17} aria-hidden="true" />
          Browse files
        </Button>

        <input
          ref={inputRef}
          type="file"
          accept=".mp4,.webm,.mov,video/mp4,video/webm,video/quicktime"
          className="sr-only"
          onChange={(e) => {
            handleFile(e.target.files?.[0]);
            e.target.value = '';
          }}
        />
      </div>

      {error && (
        <div className="alert alert--error" role="alert">
          <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
};
