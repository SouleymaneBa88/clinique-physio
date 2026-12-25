/**
 * Traductions (ENF-10) : français par défaut, anglais au choix, mémorisé dans localStorage. Toutes
 * les chaînes affichées sont dans fr.json et en.json.
 */

import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import en from './en.json';
import fr from './fr.json';

const STORAGE_KEY = 'langue';

i18n.use(initReactI18next).init({
  resources: { fr: { translation: fr }, en: { translation: en } },
  lng: localStorage.getItem(STORAGE_KEY) ?? 'fr',
  supportedLngs: ['fr', 'en'],
  fallbackLng: 'fr',
  // React échappe déjà le texte affiché.
  interpolation: { escapeValue: false },
});

document.documentElement.lang = i18n.language;
i18n.on('languageChanged', (language) => {
  document.documentElement.lang = language;
  localStorage.setItem(STORAGE_KEY, language);
});

export default i18n;
