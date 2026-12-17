import { useState } from 'react';

import { ApiError } from './api/session';

export const errorCode = (error: unknown) => (error instanceof ApiError ? error.code : 'unknown');

/** Attente et erreur d'un formulaire. */
export function useSubmit(action: () => Promise<void>) {
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    if (sending) {
      return;
    }
    setSending(true);
    setError(null);
    try {
      await action();
    } catch (problem) {
      setError(errorCode(problem));
    } finally {
      setSending(false);
    }
  }

  return { sending, error, submit };
}
