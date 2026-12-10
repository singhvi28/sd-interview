import { useState, useRef, useCallback, useEffect } from 'react';
import { getApiUrl } from '../utils/api';

interface UseSpeechSynthesisProps {
  onBargeInInterrupted?: (spokenChars: number) => void;
}

interface QueuedSentence {
  text: string;
  audioPromise: Promise<string | null>;
}

/**
 * Reliable neural TTS playback using the backend /api/tts (edge-tts MP3) endpoint
 * played through HTML5 Audio, with automatic fallback to browser speechSynthesis.
 * Works reliably on Linux, Brave, Firefox, and Chrome without OS voice setup.
 */
export function useSpeechSynthesis({ onBargeInInterrupted }: UseSpeechSynthesisProps = {}) {
  const [isSpeaking, setIsSpeaking] = useState(false);

  const queueRef = useRef<QueuedSentence[]>([]);
  const isPlayingRef = useRef(false);
  const activeAudioRef = useRef<HTMLAudioElement | null>(null);
  const activeObjectUrlRef = useRef<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const spokenCharsRef = useRef(0);
  const playbackSessionRef = useRef(0);

  const fetchTtsAudioUrl = useCallback(async (text: string, signal: AbortSignal): Promise<string | null> => {
    try {
      const res = await fetch(getApiUrl('/api/tts'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
        signal
      });
      if (!res.ok || res.status === 204) return null;
      const blob = await res.blob();
      if (!blob || blob.size === 0) return null;
      return URL.createObjectURL(blob);
    } catch {
      return null;
    }
  }, []);

  const fallbackBrowserSpeak = useCallback((text: string): Promise<void> => {
    return new Promise((resolve) => {
      if (!('speechSynthesis' in window) || window.speechSynthesis.getVoices().length === 0) {
        resolve();
        return;
      }
      const utter = new SpeechSynthesisUtterance(text);
      utter.rate = 1.05;
      utter.onend = () => resolve();
      utter.onerror = () => resolve();
      window.speechSynthesis.speak(utter);
    });
  }, []);

  const cleanupActiveAudio = useCallback(() => {
    if (activeAudioRef.current) {
      activeAudioRef.current.pause();
      activeAudioRef.current.src = '';
      activeAudioRef.current = null;
    }
    if (activeObjectUrlRef.current) {
      URL.revokeObjectURL(activeObjectUrlRef.current);
      activeObjectUrlRef.current = null;
    }
  }, []);

  const playNextInQueue = useCallback(async (sessionToken: number) => {
    if (sessionToken !== playbackSessionRef.current) return;

    if (queueRef.current.length === 0) {
      isPlayingRef.current = false;
      setIsSpeaking(false);
      return;
    }

    isPlayingRef.current = true;
    setIsSpeaking(true);

    const item = queueRef.current.shift()!;
    const audioUrl = await item.audioPromise;

    if (sessionToken !== playbackSessionRef.current) {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      return;
    }

    if (audioUrl) {
      activeObjectUrlRef.current = audioUrl;
      await new Promise<void>((resolve) => {
        const audio = new Audio(audioUrl);
        activeAudioRef.current = audio;

        const finish = () => {
          cleanupActiveAudio();
          spokenCharsRef.current += item.text.length + 1;
          resolve();
        };

        audio.onended = finish;
        audio.onerror = finish;
        audio.play().catch((err) => {
          console.warn('Audio playback blocked or failed:', err);
          finish();
        });
      });
    } else {
      await fallbackBrowserSpeak(item.text);
      spokenCharsRef.current += item.text.length + 1;
    }

    if (sessionToken === playbackSessionRef.current) {
      playNextInQueue(sessionToken);
    }
  }, [cleanupActiveAudio, fallbackBrowserSpeak]);

  const cancel = useCallback(
    (notifyBargeIn: boolean = false): number => {
      playbackSessionRef.current += 1;
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }

      // Revoke any pre-fetched URLs in queue
      const pending = queueRef.current;
      queueRef.current = [];
      pending.forEach((p) => {
        p.audioPromise.then((url) => {
          if (url) URL.revokeObjectURL(url);
        });
      });

      cleanupActiveAudio();
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }

      isPlayingRef.current = false;
      setIsSpeaking(false);

      const finalSpokenChars = spokenCharsRef.current;
      spokenCharsRef.current = 0;

      if (notifyBargeIn && finalSpokenChars > 0) {
        onBargeInInterrupted?.(finalSpokenChars);
      }
      return finalSpokenChars;
    },
    [cleanupActiveAudio, onBargeInInterrupted]
  );

  const enqueueSentence = useCallback(
    (sentence: string) => {
      const clean = sentence
        .replace(/[*_#`[\]()]/g, ' ')
        .replace(/https?:\/\/\S+/g, 'link')
        .replace(/\s+/g, ' ')
        .trim();
      if (!clean) return;

      if (!abortControllerRef.current) {
        abortControllerRef.current = new AbortController();
      }

      const audioPromise = fetchTtsAudioUrl(clean, abortControllerRef.current.signal);
      queueRef.current.push({ text: clean, audioPromise });

      if (!isPlayingRef.current) {
        playNextInQueue(playbackSessionRef.current);
      }
    },
    [fetchTtsAudioUrl, playNextInQueue]
  );

  const speak = useCallback(
    (text: string) => {
      if (!text.trim()) return;
      cancel(false);
      enqueueSentence(text);
    },
    [cancel, enqueueSentence]
  );

  useEffect(() => {
    return () => {
      cancel(false);
    };
  }, [cancel]);

  return {
    isSpeaking,
    speak,
    enqueueSentence,
    cancel
  };
}
