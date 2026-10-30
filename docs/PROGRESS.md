# Avancement

Règle : une étape n'est terminée que si toute la suite pytest passe et qu'elle est committée.

| Étape | Contenu | État |
| --- | --- | --- |
| 1-3 | Socle, thème, modèle, JSON, validateur E01 à E18 | Fait |
| 4 | Normalisation et SAW | Fait |
| 5 | TOPSIS | Fait |
| 6 | AHP | Fait |
| 7 | Incertitude et risque | Fait |
| 8 | ELECTRE I | Fait |
| 9 | PROMETHEE II | Fait |
| 10 | Comparaison et classement global | Fait |
| 11 | Sensibilité, Monte-Carlo, recommandation | Fait |
| 12a | ProjectService, import, export | Fait |
| 12b | Interface PySide6 | Fait |
| 12c | Modèles de projet et jeu D | Fait |
| 12d | Scénario de démonstration sur les 3 jeux | Fait |

## Points connus

- Le processus pytest quitte par `os._exit` en fin de session (voir `tests/conftest.py`) : la
  destruction de Qt y plante après de nombreuses fenêtres. L'application réelle sort proprement,
  ce que vérifie `tests/ui/test_lifecycle.py`.
- Sur le poste de développement, des accès disque et réseau se sont parfois bloqués plusieurs
  minutes, sans lien avec le code. Python 3.11 n'a pas pu être testé (seul 3.13 est installé).
- Les tests d'interface tournent sans affichage. Le contrôle visuel a été fait à part sous Windows
  (1920×1080 à 125 %) : tous les écrans et onglets, 1440×844 et 1280×720, thèmes clair et sombre,
  avec les 4 modèles. `tests/ui/test_layout.py` garde les contrôles sans coupure.
