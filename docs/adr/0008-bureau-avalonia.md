# 0008 : Construire le bureau avec Avalonia

**Statut :** proposée, en attente d'approbation (#122) · **Date :** 2026-12-17 · **Exigences :** B.8.3, section 4.1 · **Remplace :** [0005](0005-bureau-wpf.md)

## Contexte

L'application de bureau était écrite en WPF ([ADR 0005](0005-bureau-wpf.md)). WPF ne s'exécute que sous Windows : elle n'avait jamais été ouverte, car le développement se fait sous Linux. L'accueil d'une clinique peut aussi utiliser des Mac. Le cahier recommande WPF ou .NET MAUI, en C# avec MVVM.

## Options

| Option | Windows | macOS | Linux | Dans le cahier |
|---|---|---|---|---|
| WPF | Oui | Non | Non | Oui (recommandé) |
| .NET MAUI | Oui | Oui | Non | Oui |
| Avalonia | Oui | Oui | Oui | Non : demande de changement #122 |

## Décision

Avalonia 12, en C# et .NET 8, avec XAML et CommunityToolkit.Mvvm. La séparation de l'ADR 0005 est gardée :
- `Clinique.Core` : ViewModels, appels à l'API et textes, sans dépendance à l'interface, inchangé ;
- `Clinique.Desktop` : fenêtres Avalonia seulement ;
- `Clinique.Tests` : tests de `Clinique.Core`, inchangés.

## Conséquences

- La même application s'exécute sous Windows, macOS et Linux, et s'essaie sur le poste de développement.
- Les liaisons XAML sont compilées : une propriété mal nommée fait échouer la compilation.
- La CI du bureau tourne sous Linux, plus rapide que Windows.
- Avalonia a son propre XAML, proche de celui de WPF. Quelques différences : `IsVisible` au lieu de `Visibility`, styles par sélecteurs, `TextBox` avec `PasswordChar` au lieu de `PasswordBox`.
- La distribution (section 6.3) produira un paquet par système : `.exe` pour Windows, `.app` pour macOS, archive pour Linux.
