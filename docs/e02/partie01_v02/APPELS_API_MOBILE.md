# Appels d'API du mobile : 71 ou 73 ? (E02 V02 §10)

**Réponse : 73 couples méthode + chemin** (74 appels dans le code, l'un écrit deux fois). Tous ont une route dans
`nevarys/urls_beauty.py` au commit courant.

| Relevé | Valeur | Origine |
|---|---|---|
| E01-A/B, repris par E01-F à H | 71 | E01-F précise : « hérités, non recomptés » |
| Recompté au commit audité par E01-F (`0fefd84`) | 73 | `mobile/src/client.ts`, seul fichier qui appelle l'API |
| Commit de référence E02 (`760fc9a`) et commit courant | 73 | idem |

Historique de `client.ts` : 69 couples, puis 72 (`06ab3b8`), puis 73 depuis `d09c6a1` (2026-11-28). Aucune révision n'en
compte 71. La liste nominative d'E01-B n'est pas disponible ici : **les deux couples oubliés ne peuvent pas être
désignés**. Cinq couples passent par `http.del` ou `http.blob` (4 suppressions et le reçu PDF) : un comptage limité à
`get`, `post`, `put`, `patch` en donne 68.

Méthode : expressions `http.(get|post|put|patch|del|blob)` de `client.ts`, variables remplacées par `{x}`, paramètres
de requête retirés, puis résolution par Django de `/api` + chemin. Contrôle statique : il ne vérifie ni la méthode
acceptée par la vue ni la forme des réponses JSON.

```bash
git show 0fefd84:mobile/src/client.ts | grep -oE "http\.(get|post|put|patch|del|blob)\b" | wc -l
```
