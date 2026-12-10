import { useState, useEffect, useRef, useCallback } from 'react';

export interface RecordedAudioClip {
  base64: string;
  mimeType: string;
  durationSec: number;
}

/**
 * Browser-agnostic microphone recorder using standard MediaRecorder (audio/webm).
 * Works reliably in Brave, Chrome, Firefox, and Linux where Web Speech API is blocked.
 */
export function useSpeechRecognition() {
  const [isListening, setIsListening] = useState(false);
  const [hasAudioBuffered, setHasAudioBuffered] = useState(false);
  const [micError, setMicError] = useState<string | null>(null);

  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const recordStartRef = useRef<number | null>(null);
  const shouldKeepListeningRef = useRef(false);
  const mimeTypeRef = useRef<string>('audio/webm');

  const pickMimeType = () => {
    if (typeof MediaRecorder === 'undefined') return 'audio/webm';
    const candidates = [
      'audio/webm;codecs=opus',
      'audio/webm',
      'audio/ogg;codecs=opus',
      'audio/mp4'
    ];
    for (const c of candidates) {
      if (MediaRecorder.isTypeSupported(c)) return c;
    }
    return 'audio/webm';
  };

  const startFreshRecorder = useCallback((stream: MediaStream) => {
    const mimeType = pickMimeType();
    mimeTypeRef.current = mimeType;
    chunksRef.current = [];
    setHasAudioBuffered(false);

    const recorder = new MediaRecorder(stream, { mimeType });
    recorder.ondataavailable = (e: BlobEvent) => {
      if (e.data && e.data.size > 0) {
        chunksRef.current.push(e.data);
        setHasAudioBuffered(true);
      }
    };

    recorderRef.current = recorder;
    recordStartRef.current = Date.now();
    recorder.start(500);
  }, []);

  const startListening = useCallback(async () => {
    setMicError(null);
    shouldKeepListeningRef.current = true;

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMicError('Microphone access is not supported in this browser.');
      return;
    }

    try {
      let stream = streamRef.current;
      if (!stream || !stream.active) {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true
          }
        });
        streamRef.current = stream;
      }

      if (!recorderRef.current || recorderRef.current.state === 'inactive') {
        startFreshRecorder(stream);
      }
      setIsListening(true);
    } catch (err: any) {
      console.warn('Microphone access error:', err);
      shouldKeepListeningRef.current = false;
      setIsListening(false);
      setMicError(err?.message || 'Microphone permission denied.');
    }
  }, [startFreshRecorder]);

  const stopListening = useCallback(() => {
    shouldKeepListeningRef.current = false;
    setIsListening(false);
    setHasAudioBuffered(false);

    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      try {
        recorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    recorderRef.current = null;
    chunksRef.current = [];
    recordStartRef.current = null;

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  }, []);

  /**
   * Finalizes the current MediaRecorder segment (so WebM container headers are valid),
   * returns the base64-encoded audio clip, and immediately restarts recording if still active.
   */
  const flushAudio = useCallback(async (): Promise<RecordedAudioClip | null> => {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state === 'inactive') {
      return null;
    }

    const durationSec = recordStartRef.current
      ? Math.max(0.2, (Date.now() - recordStartRef.current) / 1000)
      : 1.0;

    const blob: Blob = await new Promise((resolve) => {
      const collected = [...chunksRef.current];
      const onData = (e: BlobEvent) => {
        if (e.data && e.data.size > 0) {
          collected.push(e.data);
        }
      };
      const onStop = () => {
        recorder.removeEventListener('dataavailable', onData);
        recorder.removeEventListener('stop', onStop);
        resolve(new Blob(collected, { type: mimeTypeRef.current }));
      };
      recorder.addEventListener('dataavailable', onData);
      recorder.addEventListener('stop', onStop);
      try {
        recorder.stop();
      } catch {
        resolve(new Blob(collected, { type: mimeTypeRef.current }));
      }
    });

    chunksRef.current = [];
    setHasAudioBuffered(false);

    // Immediately start a fresh recording segment if still unmuted
    if (shouldKeepListeningRef.current && streamRef.current && streamRef.current.active) {
      startFreshRecorder(streamRef.current);
    }

    if (!blob || blob.size < 400) {
      return null;
    }

    const base64: string = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onloadend = () => {
        const res = typeof reader.result === 'string' ? reader.result : '';
        const commaIdx = res.indexOf(',');
        resolve(commaIdx >= 0 ? res.slice(commaIdx + 1) : res);
      };
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });

    if (!base64) return null;
    return {
      base64,
      mimeType: mimeTypeRef.current,
      durationSec
    };
  }, [startFreshRecorder]);

  useEffect(() => {
    return () => {
      stopListening();
    };
  }, [stopListening]);

  return {
    isListening,
    hasAudioBuffered,
    micError,
    interimTranscript: '',
    isSupported: typeof MediaRecorder !== 'undefined',
    startListening,
    stopListening,
    flushAudio
  };
}
