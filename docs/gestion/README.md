# Gestion de projet

| Document | Contenu | Quand le remplir |
|---|---|---|
| [Tableau GitHub Projects](https://github.com/users/SouleymaneBa88/projects/4) | Une carte par issue : À faire, En cours, Terminé | À chaque début et fin de tâche |
| [gabarit-sprint.md](gabarit-sprint.md) | Rapport d'une semaine | Planification le lundi, bilan le vendredi |
| [feuille-de-temps.csv](feuille-de-temps.csv) | Heures travaillées, une ligne par activité | Chaque jour |
| [gabarit de compte rendu](../meetings/gabarit.md) | Rencontre avec le responsable du projet | Après chaque rencontre |
| [risques.md](risques.md) | Registre des risques | Revu chaque semaine |
| [realisations-l1.md](realisations-l1.md) | Issues et PR livrées, tirées de GitHub | Aide pour les rapports |

Le projet est réalisé par une seule personne, qui tient les quatre rôles du cahier.

## Nouveau sprint ou nouvelle rencontre

```bash
cp docs/gestion/gabarit-sprint.md docs/gestion/sprint-1.md
cp docs/meetings/gabarit.md docs/meetings/AAAA-MM-JJ.md
```

## Catégories de la feuille de temps

Une seule catégorie par ligne, pour comparer avec la répartition indicative du cahier (300 heures sur 8 semaines).

| Catégorie | Activité | Heures prévues |
|---|---|---|
| `conception` | Analyse, conception, modèle de menaces, planification | 36 |
| `api` | Serveur, base de données, règles d'affaires | 75 |
| `web` | Client web | 45 |
| `mobile` | Client mobile | 30 |
| `bureau` | Client de bureau | 30 |
| `rag` | Agent conversationnel | 30 |
| `tests` | Tests, audit de sécurité, corrections | 30 |
| `devops` | DevOps, déploiement, documentation, démonstration | 24 |

Total des heures par catégorie :

```bash
awk -F, 'NR > 1 && $3 { t[$3] += $2; s += $2 } END { for (c in t) print c, t[c]; print "total", s + 0 }' docs/gestion/feuille-de-temps.csv
```

Écrire les heures avec un point (`1.5`) et sans virgule dans la description.

Le dépôt est public : aucun renseignement personnel ni secret dans ces documents.
