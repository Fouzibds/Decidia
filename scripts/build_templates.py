"""Génère les modèles de projet de ``decidia/templates``.

Toutes les valeurs sont des données illustratives, réalistes mais fictives.
Commande : ``python -m scripts.build_templates``
"""

from __future__ import annotations

from pathlib import Path

from decidia.models import (
    CriterionKind,
    DecisionProject,
    DecisionTree,
    Direction,
    MethodConfig,
    Node,
    NodeKind,
    NormalizationTechnique,
    PayoffKind,
    PayoffMatrix,
    QualitativeScale,
)
from decidia.services import ProjectRepository

ILLUSTRATIVE = "Données illustratives."
MAXIMIZE, MINIMIZE = Direction.MAXIMIZE, Direction.MINIMIZE
TARGET = Path(__file__).resolve().parent.parent / "decidia" / "templates"
NOTE_SCALE = QualitativeScale.from_pairs(
    [("Très faible", 1), ("Faible", 2), ("Moyen", 3), ("Bon", 4), ("Excellent", 5)]
)
RISK_SCALE = QualitativeScale.from_pairs(
    [("Très faible", 1), ("Faible", 2), ("Moyen", 3), ("Élevé", 4), ("Très élevé", 5)]
)


def _fill(
    project: DecisionProject,
    criteria: list[tuple[str, dict]],
    weights: list[float],
    rows: list[tuple[str, str, list[object]]],
) -> None:
    created = [project.add_criterion(name, **fields) for name, fields in criteria]
    for criterion, weight in zip(created, weights, strict=True):
        project.set_weight(criterion.id, weight)
    for name, description, values in rows:
        alternative = project.add_alternative(name, description)
        for criterion, value in zip(created, values, strict=True):
            project.set_cell(alternative.id, criterion.id, value)


def supplier_project() -> DecisionProject:
    """Jeu A : choix d'un fournisseur stratégique."""
    project = DecisionProject(
        "Choix du fournisseur stratégique",
        f"Sélection d'un fournisseur de pièces mécaniques. {ILLUSTRATIVE}",
        "Direction des achats",
        "Fournisseur",
    )
    _fill(
        project,
        [
            ("Prix unitaire", {"unit": "DA", "direction": MINIMIZE, "lower_bound": 0}),
            (
                "Taux de défauts",
                {"unit": "%", "direction": MINIMIZE, "lower_bound": 0, "upper_bound": 100},
            ),
            ("Délai de livraison", {"unit": "jours", "direction": MINIMIZE, "lower_bound": 0}),
            (
                "Livraisons à l'heure",
                {"unit": "%", "direction": MAXIMIZE, "lower_bound": 0, "upper_bound": 100},
            ),
            ("Capacité de production", {"unit": "unités/mois", "direction": MAXIMIZE}),
            (
                "Service après-vente",
                {"direction": MAXIMIZE, "kind": CriterionKind.QUALITATIVE, "scale": NOTE_SCALE},
            ),
            (
                "Certification ISO / RSE",
                {"direction": MAXIMIZE, "kind": CriterionKind.QUALITATIVE, "scale": NOTE_SCALE},
            ),
        ],
        [0.25, 0.20, 0.15, 0.15, 0.10, 0.10, 0.05],
        [
            ("Atlas Mécanique", "Sous-traitant national", [2180, 1.8, 12, 94, 12500, "Bon", "Bon"]),
            ("Tassili Précision", "PME certifiée", [2460, 0.7, 9, 98, 9800, "Excellent", "Excellent"]),
            ("Numidia Industrie", "Grand groupe", [2050, 2.6, 15, 90, 20000, "Moyen", "Bon"]),
            ("Medjerda Fournitures", "Importateur", [1890, 4.1, 21, 85, 16000, "Faible", "Moyen"]),
            ("Hoggar Composants", "Fabricant spécialisé", [2320, 1.2, 11, 96, 8500, "Bon", "Excellent"]),
        ],
    )
    project.set_method_config(
        MethodConfig(
            "promethee",
            None,
            {
                "criteria": {
                    "C1": {"function": "linear", "q": 50, "p": 300},
                    "C2": {"function": "v_shape", "p": 2},
                    "C5": {"function": "gaussian", "s": 4000},
                }
            },
        )
    )
    project.set_method_config(MethodConfig("saw", NormalizationTechnique.MIN_MAX))
    return project


def laptop_project() -> DecisionProject:
    """Jeu B : choix d'un PC portable."""
    project = DecisionProject(
        "Choix d'un PC portable",
        f"Équipement d'une équipe d'ingénieurs. {ILLUSTRATIVE}",
        "Responsable informatique",
        "Ordinateur",
    )
    _fill(
        project,
        [
            ("Prix", {"unit": "DA", "direction": MINIMIZE, "lower_bound": 0}),
            ("Processeur", {"unit": "score", "direction": MAXIMIZE, "lower_bound": 0}),
            ("RAM", {"unit": "Go", "direction": MAXIMIZE, "lower_bound": 0}),
            ("Stockage", {"unit": "Go", "direction": MAXIMIZE, "lower_bound": 0}),
            ("Autonomie", {"unit": "h", "direction": MAXIMIZE, "lower_bound": 0}),
            ("Poids", {"unit": "kg", "direction": MINIMIZE, "lower_bound": 0}),
        ],
        [0.30, 0.25, 0.15, 0.10, 0.10, 0.10],
        [
            ("Modèle Atlas 14", "Ultraportable", [185000, 15800, 16, 512, 14, 1.3]),
            ("Modèle Sahara 15", "Polyvalent", [142000, 13200, 16, 512, 10, 1.7]),
            ("Modèle Titan 16", "Station mobile", [268000, 24500, 32, 1024, 7, 2.4]),
            ("Modèle Oasis 14", "Entrée de gamme", [98000, 9100, 8, 256, 9, 1.6]),
            ("Modèle Djurdjura 15", "Performance", [214000, 20300, 32, 1024, 9, 2.0]),
        ],
    )
    return project


def investment_project() -> DecisionProject:
    """Jeu C : choix d'un projet d'investissement."""
    project = DecisionProject(
        "Choix d'un projet d'investissement",
        f"Arbitrage entre projets candidats. {ILLUSTRATIVE}",
        "Comité d'investissement",
        "Projet",
    )
    _fill(
        project,
        [
            ("Coût", {"unit": "M DA", "direction": MINIMIZE, "lower_bound": 0}),
            ("Rentabilité", {"unit": "TRI %", "direction": MAXIMIZE}),
            (
                "Risque",
                {"direction": MINIMIZE, "kind": CriterionKind.QUALITATIVE, "scale": RISK_SCALE},
            ),
            ("Délai", {"unit": "mois", "direction": MINIMIZE, "lower_bound": 0}),
            ("Emplois créés", {"unit": "nombre", "direction": MAXIMIZE, "lower_bound": 0}),
        ],
        [0.25, 0.30, 0.20, 0.10, 0.15],
        [
            ("Unité de conditionnement", "Extension d'usine", [320, 14.5, "Moyen", 18, 45]),
            ("Plateforme logistique", "Nouveau site", [540, 17.0, "Élevé", 26, 120]),
            ("Centrale solaire", "Autoconsommation", [410, 11.0, "Faible", 14, 15]),
            ("Atelier de recyclage", "Économie circulaire", [230, 12.5, "Moyen", 12, 60]),
            ("Ligne automatisée", "Modernisation", [680, 19.5, "Très élevé", 30, 30]),
        ],
    )
    return project


def uncertainty_project() -> DecisionProject:
    """Jeu D : incertitude et risque, avec matrice des gains et arbre."""
    project = DecisionProject(
        "Fournisseur face à une demande incertaine",
        f"Gains nets sur 3 ans selon quatre états de la nature. {ILLUSTRATIVE}",
        "Direction générale",
        "Fournisseur",
    )
    _fill(
        project,
        [
            ("Prix unitaire", {"unit": "DA", "direction": MINIMIZE, "lower_bound": 0}),
            ("Fiabilité", {"unit": "%", "direction": MAXIMIZE}),
        ],
        [0.5, 0.5],
        [
            ("Atlas Mécanique", "Volumes élevés", [2180, 94]),
            ("Tassili Précision", "Haute qualité", [2460, 98]),
            ("Numidia Industrie", "Bas coûts", [2050, 90]),
            ("Hoggar Composants", "Spécialiste", [2320, 96]),
        ],
    )
    project.set_payoff_matrix(
        PayoffMatrix(
            ["A1", "A2", "A3", "A4"],
            ["Demande forte", "Demande moyenne", "Demande faible", "Rupture d'approvisionnement"],
            [
                [48.0, 26.0, 8.0, -14.0],
                [42.0, 30.0, 14.0, -4.0],
                [60.0, 24.0, -6.0, -28.0],
                [36.0, 25.0, 16.0, 2.0],
            ],
            PayoffKind.GAIN,
            [0.30, 0.40, 0.20, 0.10],
        )
    )
    project.set_method_config(MethodConfig("hurwicz", params={"alpha": 0.6}))

    def leaf(node_id: str, label: str, payoff: float, probability: float) -> Node:
        return Node(node_id, NodeKind.TERMINAL, label, payoff, probability)

    def chance(node_id: str, label: str, values: list[tuple[str, float, float]], start: int) -> Node:
        children = [
            leaf(f"N{start + index}", name, payoff, probability)
            for index, (name, payoff, probability) in enumerate(values)
        ]
        return Node(node_id, NodeKind.CHANCE, label, children=children)

    project.set_decision_tree(
        DecisionTree(
            Node(
                "N1",
                NodeKind.DECISION,
                "Choix du fournisseur",
                children=[
                    chance(
                        "N2",
                        "Tassili Précision",
                        [("Marché porteur", 42.0, 0.6), ("Marché atone", 12.0, 0.4)],
                        10,
                    ),
                    chance(
                        "N3",
                        "Numidia Industrie",
                        [("Marché porteur", 60.0, 0.6), ("Marché atone", -14.0, 0.4)],
                        20,
                    ),
                ],
            )
        )
    )
    return project


def main() -> None:
    """Écrit les quatre modèles."""
    repository = ProjectRepository()
    for name, build in (
        ("fournisseur", supplier_project),
        ("laptop", laptop_project),
        ("projet", investment_project),
        ("incertitude", uncertainty_project),
    ):
        print(repository.save(build(), TARGET / name))


if __name__ == "__main__":
    main()
