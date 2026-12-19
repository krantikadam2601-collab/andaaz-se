import { useCallback, useEffect, useRef, useState } from 'react';

interface UseVideoOptions {
  fallbackDuration: number;
  src: string | null;
}

/**
 * Synchronises real HTMLVideoElement playback when a local video URL is available,
 * and seamlessly drives a deterministic simulated playback clock when previewing mock data.
 */
export function useVideo({ fallbackDuration, src }: UseVideoOptions) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(12.0);
  const [duration, setDuration] = useState(fallbackDuration);
  const [playbackRate, setPlaybackRate] = useState(1);

  useEffect(() => {
    setDuration(fallbackDuration);
  }, [fallbackDuration, src]);

  // Simulated clock for mock demo mode (when no real uploaded video file is attached)
  useEffect(() => {
    if (src || !isPlaying) return;
    const interval = window.setInterval(() => {
      setCurrentTime((prev) => {
        const next = prev + 0.1 * playbackRate;
        if (next >= duration) {
          setIsPlaying(false);
          return duration;
        }
        return Number(next.toFixed(2));
      });
    }, 100);
    return () => window.clearInterval(interval);
  }, [src, isPlaying, duration, playbackRate]);

  // Sync playbackRate to actual video element when present
  useEffect(() => {
    if (videoRef.current) {
      videoRef.current.playbackRate = playbackRate;
    }
  }, [playbackRate, src]);

  const seek = useCallback(
    (time: number) => {
      const clamped = Math.max(0, Math.min(time, duration || fallbackDuration));
      setCurrentTime(clamped);
      if (videoRef.current && src) {
        videoRef.current.currentTime = clamped;
      }
    },
    [duration, fallbackDuration, src]
  );

  const togglePlay = useCallback(() => {
    if (videoRef.current && src) {
      if (videoRef.current.paused) {
        void videoRef.current.play();
        setIsPlaying(true);
      } else {
        videoRef.current.pause();
        setIsPlaying(false);
      }
    } else {
      setIsPlaying((prev) => !prev);
    }
  }, [src]);

  const handleTimeUpdate = useCallback(() => {
    if (videoRef.current) {
      setCurrentTime(videoRef.current.currentTime);
    }
  }, []);

  const handleLoadedMetadata = useCallback(() => {
    if (videoRef.current && Number.isFinite(videoRef.current.duration) && videoRef.current.duration > 0) {
      setDuration(videoRef.current.duration);
    }
  }, []);

  const handleEnded = useCallback(() => {
    setIsPlaying(false);
  }, []);

  return {
    videoRef,
    isPlaying,
    currentTime,
    duration,
    playbackRate,
    setPlaybackRate,
    seek,
    togglePlay,
    handleTimeUpdate,
    handleLoadedMetadata,
    handleEnded,
  };
}
