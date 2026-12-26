/**
 * Traductions FR / EN de l'application mobile (fr.json, en.json). Le français par défaut ;
 * l'anglais si le téléphone est en anglais.
 */

import { getLocales } from 'expo-localization';
import { createInstance } from 'i18next';
import { initReactI18next } from 'react-i18next';

import en from './en.json';
import fr from './fr.json';

const i18n = createInstance();

i18n.use(initReactI18next).init({
  resources: { fr: { translation: fr }, en: { translation: en } },
  // Le français est la langue par défaut ; l'anglais suit le réglage du téléphone.
  lng: getLocales()[0]?.languageCode === 'en' ? 'en' : 'fr',
  fallbackLng: 'fr',
  interpolation: { escapeValue: false },
});

export default i18n;
