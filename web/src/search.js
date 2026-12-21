/** Texte pour la recherche : sans accents ni majuscules, « Étirement » trouve « etirement ». */
export function plain(text) {
  return text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();
}

/** Vrai si l'un des textes contient la recherche (vide : tout correspond). */
export function matches(search, ...texts) {
  const wanted = plain(search.trim());
  return !wanted || texts.some((text) => text && plain(text).includes(wanted));
}
