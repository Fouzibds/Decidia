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
| D7 | Portée de la validation | `IssueScope` : un problème d'incertitude ne bloque pas les méthodes multicritères, et inversement ; `blocking_for(methods)` limite E09/E16 à la méthode concernée | Tout problème bloque tout | Les deux branches du processus sont indépendantes (section 6) | À valider |
| D8 | E03 | S'applique aussi à la matrice des gains | Pas de contrôle des gains manquants | Sinon Wald échouerait sans message nommant la cellule | À valider |
| D9 | Normalisation vectorielle hors TOPSIS | Une colonne à minimiser devient 1 − r pour SAW et ELECTRE | Interdire cette technique ; poids négatifs | La section 7.1 laisse le sens au traitement ultérieur ; 1 − r garde des scores positifs | À valider |
| D10 | TOPSIS avec une technique qui gère le sens | Toutes les colonnes sont traitées comme des bénéfices aux solutions idéales | Réappliquer le sens | Min-max, max et somme ont déjà inversé les coûts | À valider |
| D11 | Colonne constante | Min-max donne 1 ; vectorielle, max et somme gardent leur formule (la somme donne 1/m) ; dénominateur nul = 1 | 1 partout pour toutes les techniques | Les priorités AHP par la somme doivent garder une somme de 1 | À valider |
| D12 | Ex aequo | Rangs de compétition (1, 1, 3), tolérance 10⁻⁹ relative à l'échelle des scores ; rangs moyens pour Spearman | Rangs denses (1, 1, 2) | Convention usuelle ; Borda reste cohérent | À valider |
| D13 | RI au-delà de n = 10 | Valeurs de Saaty jusqu'à 15, puis Alonso et Lamata (2006) | Refuser AHP au-delà de 10 critères | Le logiciel accepte 20 critères | À valider |
| D14 | Comparaisons d'alternatives AHP (mode complet) | Stockées dans `params["alternative_matrices"][id_critère]` ; paire absente = 1 ; CR affiché dans les tableaux, sans E12 | E12 sur chaque critère | E12 porte sur le jeu de poids ; le validateur ne calcule pas | À valider |
| D15 | Mode AHP par défaut | Notation | Complet | Il ne demande aucune saisie supplémentaire | À valider |
| D16 | Identiques en TOPSIS | C = 0,5 si D⁺ + D⁻ = 0 | Erreur | Toutes les alternatives sont alors confondues : ex aequo | À valider |
| D17 | ELECTRE et poids nul | Un critère de poids nul reste dans la discordance | Le retirer | Définition de la section 7.5 ; c'est le droit de veto de la méthode | À valider |
| D18 | Vote majoritaire | Score de Copeland (victoires − défaites), départagé par Borda | Classement de Condorcet strict | Les cycles existent ; Copeland met le vainqueur de Condorcet en tête quand il existe | À valider |
| D19 | Classement analysé (sensibilité, Monte-Carlo) | Borda sur les méthodes sélectionnées, ou la méthode seule | Une méthode de référence imposée | Cohérent avec la recommandation, 1re du classement global | À valider |
| D20 | Seuil critique | L'alternative perd le rang 1 ; recherche sur la grille de 0,01 des deux côtés, puis dichotomie | Grille seule | Précision bien meilleure que 0,01 | À valider |
| D21 | Ex aequo en Monte-Carlo | Un tirage où la référence est 1re à égalité compte comme stable | Le compter comme instable | Elle n'est pas dépassée | À valider |
| D22 | Formulation de la recommandation | « En tête pour 4 méthodes sur 5 » au lieu de « Classé 1er » ; la phrase de bascule figure à tous les niveaux | Texte exact du cahier | Le genre du libellé n'est pas connu ; le seuil est utile même en confiance forte | À valider |
| D23 | Ordre des couches | `services → visualization → ui` ; `visualization` n'importe pas Qt | `ui → visualization` (ordre écrit dans la consigne) | L'interface affiche les graphiques : elle doit dépendre de la visualisation, et non l'inverse. Le sens du cahier (section 11) reste : l'interface et la visualisation passent par les services | À valider |
| D24 | Observateur | `ProjectService.subscribe` en Python pur ; une classe de l'interface traduit en signaux Qt | Signaux Qt dans le service | `services/` n'a pas le droit d'importer PySide6 | À valider |
| D25 | Résultats et fichier projet | Les résultats ne sont pas enregistrés dans `.moad.json` ; ils se recalculent, et l'export JSON les contient | Les enregistrer | Évite tout résultat périmé ; le calcul est rapide | À valider |
| D26 | Noms de la façade | API en anglais (`add_alternative`, `run_methods`) | Noms français du cahier (`ajouter_alternative`) | Cohérence avec tout le code | À valider |
| D27 | Palette des graphiques | Palette du design conservée, alors qu'elle échoue au contrôle daltonisme ; orange réservé à la recommandée, gris pour les autres, marqueurs, légendes et étiquettes en secours | Palette recalculée | Consigne de fidélité au design ; la couleur n'est jamais le seul repère | À valider |
| D28 | Export CSV | Séparateur `;`, virgule décimale, UTF-8 avec BOM : un classement plus un fichier par méthode | Format anglo-saxon | Ouverture directe dans un tableur français | À valider |
| D29 | Rapport PDF et PNG | `visualization` produit des octets, `ExportService` les écrit | Écriture directe | Seuls les services écrivent des fichiers | À valider |
| D30 | Ligne courte dans Excel | Une feuille est rectangulaire : la cellule absente devient une valeur manquante (E03), sans E18 | E18 | Impossible à distinguer d'une cellule vide | À valider |
| D31 | Extension de fichier | `.moad.json` (cahier des charges) | `.dcd` (maquettes) | Le cahier des charges fait foi ; les libellés de l'accueil sont adaptés | À valider |
| D32 | Menu Fichier/Édition/Calcul/Aide | Présent, en plus de la coquille du design | Le retirer (absent des maquettes) | La section 9 l'exige | À valider |
| D33 | Vocabulaire du projet | Un seul champ, le libellé singulier ; pluriel calculé (ajout d'un s), pas de genre, de préfixe d'identifiant, de fonction ni d'organisation | Ajouter ces champs au modèle | Le cahier ne liste que le libellé ; les boutons disent « Ajouter : fournisseur » | À valider |
| D34 | Accès aux étapes | Étapes 1 à 3 toujours ouvertes ; 4 dès qu'il y a alternatives et critères ; 5 si 1 à 4 sont valides ; 6 à 8 après un calcul ; 9 dès qu'un projet est ouvert. Si une modification invalide l'étape affichée, l'utilisateur est ramené à la matrice | Verrou strict étape par étape | Reprend les états des maquettes ; la saisie reste libre | À valider |
| D35 | Dialogue d'import | Sélecteur de fichier puis bilan ; séparateur et encodage détectés | Dialogue d'aperçu et de correspondance des colonnes des maquettes | Non exigé par le cahier ; **reste à faire si l'équipe le veut** | À valider |
| D36 | Annulation du calcul des méthodes | Seule la simulation Monte-Carlo s'annule | Bouton d'annulation aussi pour les méthodes | Les méthodes durent moins de 2 s | À valider |
| D37 | Aperçu du rapport | Pas de vignettes de pages ; hero, confiance, exports et choix des sections | Aperçu PDF page par page | Aurait exigé un moteur de rendu PDF ; **reste à faire si l'équipe le veut** | À valider |
| D38 | Polices | Inter non embarquée : repli Segoe UI (Windows) puis police système | Embarquer Inter et JetBrains Mono | Fichiers non présents dans le bundle et réseau instable pendant le développement ; **à ajouter** dans `ui/theme/fonts` | À valider |
| D39 | Comparaisons d'alternatives AHP | Dialogue dédié, ouvert depuis la carte AHP de l'écran Méthodes | Écran séparé | Reste optionnel, au mode complet | À valider |
| D40 | Rapport en thème sombre | Le PDF et les PNG utilisent toujours le thème clair | Suivre le thème de l'écran | Un rapport s'imprime sur fond blanc (les maquettes figent aussi la page blanche) | À valider |
| D41 | Fermeture pendant un calcul | La fenêtre arrête et attend les tâches de fond avant de se fermer | Fermeture immédiate | Détruire un `QThread` actif interrompt tout le processus | À valider |
| D42 | Sortie de l'étape Projet | Chaque champ s'enregistre en perdant le focus ; rien n'est enregistré à la sortie de l'écran | Enregistrer en quittant l'écran | La version initiale écrasait le projet avec des champs périmés | À valider |
| D43 | Tableaux trop larges pour la fenêtre | Sous une largeur de colonne lisible, le tableau défile au lieu de couper le texte (dès 1280 px pour l'étape 3) | Réduire les colonnes jusqu'à tronquer, panneau latéral repliable | Défiler ne cache aucune donnée ; le panneau reste visible | À valider |
