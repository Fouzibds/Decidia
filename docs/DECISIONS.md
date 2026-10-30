# Décisions à valider

Choix pris en autonomie quand le cahier des charges ne tranchait pas : choix, alternatives écartées,
raison. Les décisions D1 à D4 ont déjà été validées par l'équipe à la fin de l'étape 1.

| # | Sujet | Choix | Alternatives écartées | Raison | État |
| --- | --- | --- | --- | --- | --- |
| D1 | API du validateur | `Validator.validate(project)` | `ValidationContext` séparé | Le projet porte déjà configurations, gains et arbre | Validée |
| D2 | E09 | Couvre aussi la normalisation par la somme | Normalisation par le max seule | La somme divise aussi par x sur un critère à minimiser | Validée |
| D3 | Périmètre de validation | Alternatives actives et jeu de poids actif | Tout contrôler | Un élément hors calcul ne doit rien bloquer | Validée |
| D4 | E12 | CR stocké ; paire citée = plus grand écart au rapport des poids | Recalcul dans le validateur | Le validateur ne calcule rien | Validée |
| D5 | Clé PROMETHEE | `params["criteria"][id] = {"function", "q", "p", "s"}`, valeurs de `PreferenceKind` : `usual`, `u_shape`, `v_shape`, `level`, `linear`, `gaussian` | Clé française `fonction` | Toutes les clés JSON du projet sont en anglais | À valider |
| D6 | E16 | Seuil requis absent = erreur ; `s` > 0 ; critère inconnu = erreur ; les anciennes clés globales `q`/`p` ne sont plus lues | Valeurs par défaut implicites | Un seuil oublié fausserait le résultat sans le dire | À valider |
