import { useState, useEffect, useRef, useCallback } from 'react';

interface UseSpeechRecognitionOptions {
  onUtterance?: (text: string, isFinal: boolean, durationSec?: number) => void;
  lang?: string;
}

export function useSpeechRecognition({ onUtterance, lang = 'en-US' }: UseSpeechRecognitionOptions = {}) {
  const [isListening, setIsListening] = useState(false);
  const [interimTranscript, setInterimTranscript] = useState('');
  const [isSupported, setIsSupported] = useState(true);
  const recognitionRef = useRef<any>(null);
  const shouldListenRef = useRef(false);
  const utteranceStartRef = useRef<number | null>(null);

  useEffect(() => {
    const SpeechRecognition =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setIsSupported(false);
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = lang;

    recognition.onresult = (event: any) => {
      let interim = '';
      let finalStr = '';

      if (utteranceStartRef.current === null) {
        utteranceStartRef.current = Date.now();
      }

      for (let i = event.resultIndex; i < event.results.length; ++i) {
        const transcriptPart = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalStr += transcriptPart;
        } else {
          interim += transcriptPart;
        }
      }

      const elapsedSec = utteranceStartRef.current
        ? Math.max(0.1, (Date.now() - utteranceStartRef.current) / 1000)
        : 0;

      setInterimTranscript(interim);

      if (finalStr && onUtterance) {
        utteranceStartRef.current = null;
        onUtterance(finalStr.trim(), true, elapsedSec);
        setInterimTranscript('');
      } else if (interim && onUtterance) {
        onUtterance(interim.trim(), false, elapsedSec);
      }
    };

    recognition.onerror = (event: any) => {
      // Don't log aborts
      if (event.error !== 'aborted' && event.error !== 'no-speech') {
        console.warn('SpeechRecognition error:', event.error);
      }
    };

    recognition.onend = () => {
      // Auto-restart if candidate wants to keep listening
      if (shouldListenRef.current) {
        try {
          recognition.start();
        } catch {
          // ignore already started errors
        }
      } else {
        setIsListening(false);
      }
    };

    recognitionRef.current = recognition;

    return () => {
      shouldListenRef.current = false;
      utteranceStartRef.current = null;
      if (recognitionRef.current) {
        recognitionRef.current.abort();
      }
    };
  }, [lang, onUtterance]);

  const startListening = useCallback(() => {
    if (!recognitionRef.current) return;
    shouldListenRef.current = true;
    try {
      recognitionRef.current.start();
      setIsListening(true);
    } catch {
      // already active
    }
  }, []);

  const stopListening = useCallback(() => {
    shouldListenRef.current = false;
    utteranceStartRef.current = null;
    if (!recognitionRef.current) return;
    try {
      recognitionRef.current.stop();
      setIsListening(false);
      setInterimTranscript('');
    } catch {
      // ignore
    }
  }, []);

  const toggleListening = useCallback(() => {
    if (isListening) {
      stopListening();
    } else {
      startListening();
    }
  }, [isListening, startListening, stopListening]);

  return {
    isListening,
    interimTranscript,
    isSupported,
    startListening,
    stopListening,
    toggleListening
  };
}
