# 0005 : Construire le bureau avec WPF et isoler la logique

**Statut :** remplacée par [0008](0008-bureau-avalonia.md) · **Date :** 2026-12-16 · **Exigences :** B.8.3

## Contexte

L'accueil a besoin d'une grille horaire riche, de l'impression et d'un mode hors ligne. Le cahier recommande WPF et demande le modèle MVVM. Le développement se fait sous Linux, où WPF ne s'exécute pas.

## Options

| Option | Avantage | Limite |
|---|---|---|
| WPF, tout dans un projet | Simple | Rien ne se teste sous Linux |
| WPF, logique dans un projet séparé | Logique testable partout | Un projet de plus |
| .NET MAUI | Plus récent | Moins adapté à une grille dense, et pas de version Linux |

## Décision

Trois projets :
- `Clinique.Core` : ViewModels, appels à l'API et textes, sans dépendance à WPF ;
- `Clinique.Desktop` : fenêtres WPF seulement ;
- `Clinique.Tests` : tests de `Clinique.Core`.

## Conséquences

- La logique se teste sous Linux, et la CI compile tout sous Windows.
- L'apparence doit être vérifiée sur un vrai Windows avant chaque livrable.
- Le cahier demande .NET 8, dont le soutien a pris fin en novembre 2026. Le passage à .NET 10 est proposé à l'enseignant.
