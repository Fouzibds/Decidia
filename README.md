# Decidia

Logiciel de bureau d'aide à la décision multicritère, développé en Python et PySide6 dans le cadre
du module MOAD. Il conduit un décideur de la définition d'un problème de choix jusqu'à une
recommandation argumentée, quel que soit le domaine : seules les données du projet changent.

## État d'avancement

| Étape | Contenu | État |
| --- | --- | --- |
| 1 | Socle du projet, thème clair et sombre, modèle, sauvegarde JSON, validateur E01 à E18 | Terminée |
| Suite | Méthodes de calcul, analyses, interface, exports | À venir |

L'application ne se lance pas encore : `decidia/main.py` est un point d'entrée provisoire.

## Installation

Python 3.11 ou plus récent est requis.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
```

Sous Linux, utiliser `.venv/bin/python`.

## Tests

```bash
.venv/Scripts/python -m pytest
.venv/Scripts/python -m pytest --cov --cov-report=term-missing
```

## Architecture

```
decidia/
├── main.py           point d'entrée
├── models/           données du problème, aucun calcul
├── core/             logique métier (validation en place, méthodes à venir)
├── services/         lecture et écriture des fichiers
├── visualization/    graphiques et rapport, sans Qt
├── ui/               interface PySide6 et thème
└── templates/        projets prêts à l'emploi
tests/                unit/, integration/, validation/, data/
```

Le cœur métier n'importe jamais PySide6 et ne contient aucun mot propre à un domaine. Ces deux
règles sont vérifiées par `tests/unit/test_architecture.py`.

## Format de fichier

Un projet est enregistré dans un fichier `.moad.json` en UTF-8 :

```json
{
  "format": "decidia-project",
  "schema_version": 1,
  "project": {}
}
```

Un fichier illisible, mal formé ou d'une version inconnue est refusé avec l'erreur E18.

## Thème

Les jetons de design sont dans `decidia/ui/theme/tokens.py`. `light.qss` et `dark.qss` sont générés
à partir de `decidia.qss.tpl` :

```bash
.venv/Scripts/python -m decidia.ui.theme.build_qss
```
