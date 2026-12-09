import { useState, useEffect, useRef, useCallback } from 'react';

interface UseSpeechSynthesisProps {
  onBargeInInterrupted?: (spokenChars: number) => void;
}

export function useSpeechSynthesis({ onBargeInInterrupted }: UseSpeechSynthesisProps = {}) {
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const selectedVoiceRef = useRef<SpeechSynthesisVoice | null>(null);
  const sentenceQueueRef = useRef<string[]>([]);
  const isPlayingRef = useRef<boolean>(false);
  const spokenCharsRef = useRef<number>(0);
  const currentUtteranceOffsetRef = useRef<number>(0);

  useEffect(() => {
    if (!('speechSynthesis' in window)) return;

    const updateVoices = () => {
      const available = window.speechSynthesis.getVoices();
      setVoices(available);

      // Prioritize natural sounding English voices
      const naturalVoice =
        available.find((v) => v.lang.startsWith('en') && (v.name.includes('Google') || v.name.includes('Natural') || v.name.includes('Premium'))) ||
        available.find((v) => v.lang.startsWith('en')) ||
        available[0];

      if (naturalVoice) {
        selectedVoiceRef.current = naturalVoice;
      }
    };

    updateVoices();
    window.speechSynthesis.onvoiceschanged = updateVoices;
  }, []);

  const cancel = useCallback((notifyBargeIn: boolean = false): number => {
    if (!('speechSynthesis' in window)) return 0;
    sentenceQueueRef.current = [];
    isPlayingRef.current = false;
    const finalSpokenChars = spokenCharsRef.current;

    window.speechSynthesis.cancel();
    setIsSpeaking(false);
    spokenCharsRef.current = 0;
    currentUtteranceOffsetRef.current = 0;

    if (notifyBargeIn && finalSpokenChars > 0) {
      onBargeInInterrupted?.(finalSpokenChars);
    }
    return finalSpokenChars;
  }, [onBargeInInterrupted]);

  const playNextInQueue = useCallback(() => {
    if (!('speechSynthesis' in window)) return;
    if (sentenceQueueRef.current.length === 0) {
      isPlayingRef.current = false;
      setIsSpeaking(false);
      return;
    }

    const text = sentenceQueueRef.current.shift()!;
    const cleanText = text
      .replace(/[*_#`[\]()]/g, ' ')
      .replace(/https?:\/\/\S+/g, 'link')
      .replace(/\s+/g, ' ')
      .trim();

    if (!cleanText) {
      playNextInQueue();
      return;
    }

    isPlayingRef.current = true;
    setIsSpeaking(true);

    const utterance = new SpeechSynthesisUtterance(cleanText);
    if (selectedVoiceRef.current) {
      utterance.voice = selectedVoiceRef.current;
    }
    utterance.rate = 1.05;
    utterance.pitch = 1.0;

    utterance.onboundary = (e) => {
      if (typeof e.charIndex === 'number') {
        currentUtteranceOffsetRef.current = e.charIndex;
      }
    };

    utterance.onend = () => {
      spokenCharsRef.current += cleanText.length + 1;
      currentUtteranceOffsetRef.current = 0;
      playNextInQueue();
    };

    utterance.onerror = () => {
      currentUtteranceOffsetRef.current = 0;
      playNextInQueue();
    };

    window.speechSynthesis.speak(utterance);
  }, []);

  const enqueueSentence = useCallback(
    (sentence: string) => {
      if (!('speechSynthesis' in window) || !sentence.trim()) return;
      sentenceQueueRef.current.push(sentence);
      if (!isPlayingRef.current) {
        playNextInQueue();
      }
    },
    [playNextInQueue]
  );

  const speak = useCallback(
    (text: string, onEnd?: () => void) => {
      if (!('speechSynthesis' in window) || !text.trim()) return;
      cancel(false);
      enqueueSentence(text);
    },
    [cancel, enqueueSentence]
  );

  return {
    isSpeaking,
    speak,
    enqueueSentence,
    cancel,
    voices
  };
}
