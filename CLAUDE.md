# Decidia

Logiciel de bureau d'aide à la décision multicritère (projet universitaire, module MOAD).
Les spécifications font foi : `Cahier des charges` (fourni par l'équipe). Interface en français.

## Règles d'architecture

- Python 3.11+, POO stricte : classes, héritage, classes abstraites, encapsulation.
- Couches : `models/` → `core/` → `services/` → `visualization/` → `ui/`. Une couche ne dépend
  que de celles qui la précèdent. Les écrans passent toujours par les services.
- `visualization/` n'importe pas Qt : elle rend des figures Matplotlib et des octets (PDF, PNG).
- **`models/`, `core/` et `services/` n'importent jamais PySide6.**
- **Aucun mot de domaine dans le code métier** (fournisseur, prix, PC…). Tout ce qui dépend du
  domaine vit dans les données du projet : noms, unités, sens, libellé des alternatives, échelles.
  Passer d'un problème à un autre ne demande aucune modification du code.
- Seuls les services lisent et écrivent des fichiers.
- Extensibilité : ajouter une méthode ou une règle = écrire une classe et l'enregistrer.

## Règles métier

- Les poids vivent uniquement dans `WeightSet` ; `Criterion` n'en stocke aucun.
- Un calcul n'est jamais lancé sur des données invalides : la validation doit être sans erreur
  bloquante.
- Aucune correction silencieuse : une correction est proposée (`ValidationIssue.fix`), puis
  acceptée par l'utilisateur.
- Toute modification d'un projet passe par `DecisionProject`, qui garde la matrice et tous les
  jeux de poids alignés.
- Le format `.moad.json` est versionné (`schema_version`). Toute évolution incompatible augmente
  la version ; une version inconnue déclenche E18.

## Design

- Le handoff Claude Design est une **référence visuelle uniquement** : aucun HTML, CSS ou JS dans
  le projet. L'interface est en widgets Qt + QSS.
- Les couleurs, polices, espacements et rayons viennent de `ui/theme/tokens.py`.
- `light.qss` et `dark.qss` sont **générés** : modifier `decidia.qss.tpl` ou `tokens.py`, puis
  lancer `python -m decidia.ui.theme.build_qss`.
- Variantes par propriété dynamique : `variant`, `state`, `role`, `size`, `type`.
- Un seul orange fort par écran ; jamais de petit texte orange sur fond clair ; un statut n'est
  jamais indiqué par la couleur seule.

## Qualité

- PEP 8, annotations de type, docstrings en français, `logging` plutôt que `print`.
- Couverture ≥ 80 % sur le cœur métier. Résultats de référence à 10⁻⁶ près.
- Chaque règle de validation a un test qui la déclenche et un test qui ne la déclenche pas.

## Commandes

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest
.venv/Scripts/python -m pytest --cov --cov-report=term-missing
.venv/Scripts/python -m decidia.ui.theme.build_qss
```

Sous Linux, remplacer `.venv/Scripts/python` par `.venv/bin/python`.

## État du projet

Étape 1 terminée : socle, thème, modèle, persistance JSON, validateur E01 à E18. Les méthodes de
calcul et l'interface ne démarrent qu'après validation explicite de l'équipe.
