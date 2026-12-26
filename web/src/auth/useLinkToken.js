/**
 * Jeton reçu par courriel (vérification de l'adresse, nouveau mot de passe, invitation du
 * personnel). Placé après « # », il n'est envoyé à aucun serveur ni journal.
 */

import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

const TOKEN = /^[A-Za-z0-9_-]{43}$/;

/** Lit le jeton placé après « # », puis l'efface de la barre d'adresse et de l'historique. */
export function useLinkToken() {
  const { hash, pathname } = useLocation();
  const navigate = useNavigate();
  // Même forme que l'API (43 caractères) : un lien abîmé est refusé sans appel.
  const [token] = useState(() => {
    const value = new URLSearchParams(hash.slice(1)).get('jeton');
    return value && TOKEN.test(value) ? value : null;
  });

  useEffect(() => {
    if (hash) navigate(pathname, { replace: true });
  }, [hash, pathname, navigate]);

  return token;
}
