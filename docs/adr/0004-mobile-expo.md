# 0004 : Construire le mobile avec Expo

**Statut :** acceptée · **Date :** 2026-12-16 · **Exigences :** B.8.2

## Contexte

L'application du patient a besoin d'un stockage sécurisé, de notifications et d'un mode hors ligne pour les exercices. Le cahier permet React Native avec Expo ou .NET MAUI.

## Options

| Option | Avantage | Limite |
|---|---|---|
| Expo | Réutilise React, s'essaie vite sur un téléphone | Versions de React et de React Native fixées par Expo |
| .NET MAUI | Réutilise C# | Pas de développement sous Linux pris en charge par Microsoft |

## Décision

Expo avec TypeScript.

## Conséquences

- Le web reste en React 18, comme l'exige le cahier, alors que le mobile suit la version imposée par Expo. Les composants ne sont pas partagés.
- `SecureStore` protège le jeton de rafraîchissement.
- Les notifications poussées demandent une version compilée de l'application : Expo Go ne suffit pas sur Android. À prévoir pour L3.
