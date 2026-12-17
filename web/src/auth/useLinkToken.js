import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

/** Lit le jeton placé après « # », puis l'efface de la barre d'adresse et de l'historique. */
export function useLinkToken() {
  const { hash, pathname } = useLocation();
  const navigate = useNavigate();
  const [token] = useState(() => new URLSearchParams(hash.slice(1)).get('jeton'));

  useEffect(() => {
    if (hash) navigate(pathname, { replace: true });
  }, [hash, pathname, navigate]);

  return token;
}
