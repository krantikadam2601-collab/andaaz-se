import { API_BASE_URL, IS_MOCK_MODE } from './api';

export const ALLOWED_VIDEO_TYPES = ['video/mp4', 'video/webm', 'video/quicktime'];
export const ALLOWED_VIDEO_EXTENSIONS = ['.mp4', '.webm', '.mov'];
export const MAX_VIDEO_SIZE_BYTES = 200 * 1024 * 1024; // 200 MB

export interface UploadResult {
  video_id: string;
  filename: string;
  size: number;
  source: 'mock' | 'backend';
  notice: string;
}

export function validateVideoFile(file: File): string | null {
  const lowerName = file.name.toLowerCase();
  const hasAllowedExt = ALLOWED_VIDEO_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
  const hasAllowedType = ALLOWED_VIDEO_TYPES.includes(file.type) || hasAllowedExt;

  if (!hasAllowedType) {
    return 'Unsupported file format. Please choose an MP4, WebM, or MOV video file.';
  }
  if (file.size === 0) {
    return 'The selected file is empty. Please choose a valid video.';
  }
  if (file.size > MAX_VIDEO_SIZE_BYTES) {
    return 'File exceeds the 200 MB browser upload limit. Please select a smaller clip.';
  }
  return null;
}

/**
 * Uploads a video file to the configured backend, or runs a clearly labelled
 * mock upload progression when VITE_API_BASE_URL is unset.
 */
export async function uploadVideo(
  file: File,
  onProgress: (percent: number) => void,
  signal?: AbortSignal
): Promise<UploadResult> {
  if (IS_MOCK_MODE) {
    const steps = [18, 42, 68, 86, 100];
    for (const value of steps) {
      if (signal?.aborted) {
        throw new DOMException('Upload cancelled', 'AbortError');
      }
      await new Promise((resolve) => setTimeout(resolve, 260));
      onProgress(value);
    }
    return {
      video_id: `mock_${Date.now()}`,
      filename: file.name,
      size: file.size,
      source: 'mock',
      notice:
        'Mock workflow complete. Your video stayed in the browser and was not sent to a backend server.',
    };
  }

  // Real backend adapter placeholder — endpoint path to be confirmed with backend teammate.
  const formData = new FormData();
  formData.append('file', file);
  onProgress(20);
  const response = await fetch(`${API_BASE_URL}/upload`, {
    method: 'POST',
    body: formData,
    signal,
  });
  if (!response.ok) {
    throw new Error(`Upload failed (${response.status}).`);
  }
  const data = (await response.json()) as { video_id: string };
  onProgress(60);

  // Run FFmpeg + AI processing (synchronous on the backend)
  const proc = await fetch(`${API_BASE_URL}/process/${data.video_id}`, {
    method: 'POST',
    signal,
  });
  if (!proc.ok) {
    throw new Error(`Processing failed (${proc.status}).`);
  }
  onProgress(100);
  return {
    video_id: data.video_id,
    filename: file.name,
    size: file.size,
    source: 'backend',
    notice: 'Video uploaded and processed by the backend.',
  };
}
