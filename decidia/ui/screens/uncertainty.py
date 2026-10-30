"""Écran 9 : décision sous incertitude, risque et arbre de décision."""

from __future__ import annotations

import math
from collections.abc import Iterable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QFont, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from decidia.models import (
    DecisionTree,
    MethodConfig,
    Node,
    NodeKind,
    PayoffKind,
    PayoffMatrix,
)
from decidia.services import ValidationBlocked
from decidia.ui.context import AppContext
from decidia.ui.dialogs import TextDialog
from decidia.ui.screens.base import StepScreen
from decidia.ui.text import format_fixed, format_number, parse_french
from decidia.ui.widgets.common import (
    Banner,
    Card,
    Field,
    InfoNote,
    button,
    clear_layout,
    configure_table,
    label,
)

_NODE_LABELS = {
    NodeKind.DECISION: "Décision",
    NodeKind.CHANCE: "Hasard",
    NodeKind.TERMINAL: "Terminal",
}
_LEVEL_WIDTH = 190
_LEAF_HEIGHT = 64


class TreeCanvas(QGraphicsView):
    """Dessine l'arbre : carré = décision, cercle = hasard, triangle = terminal."""

    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self._context = context
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setMinimumHeight(420)
        self.setRenderHint(self.renderHints().Antialiasing)

    def draw(
        self,
        tree: DecisionTree | None,
        optimal: Iterable[str],
        values: dict[str, float],
    ) -> None:
        """Redessine l'arbre, chemin optimal en orange."""
        self._scene.clear()
        if tree is None or tree.root is None:
            return
        positions: dict[str, QPointF] = {}
        self._layout(tree.root, 0, [0.0], positions)
        chosen = set(optimal)
        self._draw_node(tree.root, positions, chosen, values)
        self._scene.setSceneRect(self._scene.itemsBoundingRect().adjusted(-24, -24, 24, 24))

    def _layout(
        self,
        node: Node,
        depth: int,
        cursor: list[float],
        positions: dict[str, QPointF],
    ) -> float:
        if not node.children:
            y = cursor[0]
            cursor[0] += _LEAF_HEIGHT
        else:
            ys = [self._layout(child, depth + 1, cursor, positions) for child in node.children]
            y = sum(ys) / len(ys)
        positions[node.id] = QPointF(depth * _LEVEL_WIDTH, y)
        return y

    def _draw_node(
        self,
        node: Node,
        positions: dict[str, QPointF],
        chosen: set[str],
        values: dict[str, float],
    ) -> None:
        theme = self._context.theme
        point = positions[node.id]
        for child in node.children:
            target = positions[child.id]
            on_path = node.id in chosen and child.id in chosen
            pen = QPen(
                theme.color("color.accent.decision" if on_path else "color.border.strong"),
                3.5 if on_path else 1.5,
            )
            path = QPainterPath(point)
            middle = (point.x() + target.x()) / 2
            path.lineTo(middle, point.y())
            path.lineTo(middle, target.y())
            path.lineTo(target)
            self._scene.addPath(path, pen)
            text = child.label or child.id
            if child.probability is not None:
                text += f" · {format_fixed(child.probability)}"
            self._add_text(text, QPointF(middle + 6, target.y() - 20), "color.text.secondary")
            self._draw_node(child, positions, chosen, values)
        ink = "color.accent.decision" if node.id in chosen else "color.text.primary"
        brush = QBrush(theme.color(ink))
        outline = QPen(theme.color("color.bg.surface-alt"), 2)
        if node.kind is NodeKind.DECISION:
            self._scene.addRect(QRectF(point.x() - 12, point.y() - 12, 24, 24), outline, brush)
        elif node.kind is NodeKind.CHANCE:
            self._scene.addEllipse(QRectF(point.x() - 11, point.y() - 11, 22, 22), outline, brush)
        else:
            triangle = QPolygonF(
                [
                    point + QPointF(-9, -10),
                    point + QPointF(11, 0),
                    point + QPointF(-9, 10),
                ]
            )
            self._scene.addPolygon(triangle, outline, brush)
        value = values.get(node.id, node.payoff)
        if value is not None:
            self._add_text(
                f"VE {format_number(round(value, 2))}",
                point + QPointF(-14, 14),
                "color.text.muted",
            )

    def _add_text(self, text: str, position: QPointF, token: str) -> None:
        item = self._scene.addText(text)
        font = QFont(self.font())
        font.setPixelSize(11)
        item.setFont(font)
        item.setDefaultTextColor(self._context.theme.color(token))
        item.setPos(position)


class UncertaintyScreen(StepScreen):
    """Module indépendant : il n'influence pas la recommandation multicritère."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(context, "Analyse complémentaire", "Incertitude et risque")
        self._updating = False
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_criteria(), "Critères de décision")
        self.tabs.addTab(self._build_tree(), "Arbre de décision")
        self.tabs.currentChanged.connect(lambda _: self.refresh())
        self.body.addWidget(self.tabs, 1)
        self.footer.set_message(
            "Module indépendant : n'influence pas la recommandation multicritère."
        )
        self.back_button(8, "Recommandation et export")

    # Critères

    def _build_criteria(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(16)
        self.kind = QComboBox()
        self.kind.addItem("Gains", PayoffKind.GAIN)
        self.kind.addItem("Coûts", PayoffKind.COST)
        self.kind.currentIndexChanged.connect(lambda _: self._save_matrix())
        self.add_state_button = button(
            self.context, "Ajouter un état", "ghost", "plus", "sm", self.add_state
        )
        self.create_button = button(
            self.context, "Créer la matrice", "primary", "plus", "sm", self.create_matrix
        )
        matrix = Card(
            "Matrice des gains",
            actions=[self.create_button, self.kind, self.add_state_button],
            padding=0,
            spacing=0,
        )
        self.payoffs = QTableWidget()
        configure_table(self.payoffs, 38, editable=True)
        self.payoffs.verticalHeader().setVisible(True)
        self.payoffs.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        self.payoffs.setMinimumHeight(240)
        self.payoffs.itemChanged.connect(lambda _: self._save_matrix())
        matrix.body.addWidget(self.payoffs)
        left.addWidget(matrix)
        hurwicz = Card("Coefficient d'optimisme α (Hurwicz)")
        self.alpha_value = label("", "h2")
        self.alpha = QSlider(Qt.Orientation.Horizontal)
        self.alpha.setRange(0, 100)
        self.alpha.valueChanged.connect(lambda value: self.alpha_value.setText(
            f"α = {format_fixed(value / 100)}"
        ))
        self.alpha.sliderReleased.connect(self._save_alpha)
        hurwicz.body.addWidget(self.alpha_value)
        hurwicz.body.addWidget(self.alpha)
        hurwicz.body.addWidget(label("0 · pessimiste — optimiste · 1", "small"))
        left.addWidget(hurwicz)
        left.addStretch(1)
        layout.addLayout(left, 1)

        results = Card("Résultats par critère", "valeur · choix")
        results.setFixedWidth(420)
        self.evaluate_button = button(
            self.context, "Calculer", "primary", "play", on_click=self.evaluate
        )
        results.body.addWidget(self.evaluate_button)
        self.results_area = QVBoxLayout()
        self.results_area.setSpacing(8)
        results.body.addLayout(self.results_area)
        results.body.addStretch(1)
        layout.addWidget(results)
        return page

    def create_matrix(self) -> None:
        """Crée une matrice vide : alternatives actives × deux états."""
        project = self.service.project
        ids = [item.id for item in project.active_alternatives]
        states = ["État 1", "État 2"]
        self.service.set_payoff_matrix(
            PayoffMatrix(ids, states, [[None, None] for _ in ids])
        )

    def add_state(self) -> None:
        """Ajoute une colonne à la matrice."""
        matrix = self.service.project.payoff_matrix
        if matrix is None:
            self.create_matrix()
            return
        dialog = TextDialog(self.context, "Ajouter un état", "Nom de l'état")
        if dialog.exec() and dialog.input.text().strip():
            probabilities = matrix.probabilities
            self.service.set_payoff_matrix(
                PayoffMatrix(
                    list(matrix.alternative_ids),
                    [*matrix.state_names, dialog.input.text().strip()],
                    [[*row, None] for row in matrix.values],
                    matrix.kind,
                    None if probabilities is None else [*probabilities, 0.0],
                )
            )

    def _fill_matrix(self) -> None:
        matrix = self.service.project.payoff_matrix
        self.create_button.setVisible(matrix is None)
        self.add_state_button.setVisible(matrix is not None)
        self.kind.setVisible(matrix is not None)
        self.evaluate_button.setEnabled(matrix is not None)
        self._updating = True
        if matrix is None:
            self.payoffs.setRowCount(0)
            self.payoffs.setColumnCount(0)
            self._updating = False
            return
        names = {item.id: item.name for item in self.service.project.alternatives}
        rows, columns = len(matrix.alternative_ids), len(matrix.state_names)
        self.payoffs.setRowCount(rows + 2)
        self.payoffs.setFixedHeight(46 + 38 * (rows + 2))
        self.payoffs.setColumnCount(columns)
        self.payoffs.setHorizontalHeaderLabels(list(matrix.state_names))
        self.payoffs.setVerticalHeaderLabels(
            [names[item] for item in matrix.alternative_ids] + ["Probabilité", "État (renommer)"]
        )
        self.payoffs.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.kind.setCurrentIndex(0 if matrix.kind is PayoffKind.GAIN else 1)
        for row, values in enumerate(matrix.values):
            for column, value in enumerate(values):
                text = "" if value is None else format_number(value)
                self.payoffs.setItem(row, column, QTableWidgetItem(text))
        for column, state in enumerate(matrix.state_names):
            probability = matrix.probabilities[column] if matrix.probabilities else None
            text = "" if probability is None else format_number(probability)
            self.payoffs.setItem(rows, column, QTableWidgetItem(text))
            self.payoffs.setItem(rows + 1, column, QTableWidgetItem(state))
        self._updating = False

    def _cell_number(self, row: int, column: int) -> float | None:
        item = self.payoffs.item(row, column)
        return parse_french(item.text()) if item else None

    def _save_matrix(self) -> None:
        matrix = self.service.project.payoff_matrix
        if self._updating or matrix is None:
            return
        rows, columns = len(matrix.alternative_ids), len(matrix.state_names)
        values = [
            [self._cell_number(row, column) for column in range(columns)] for row in range(rows)
        ]
        raw = [self._cell_number(rows, column) for column in range(columns)]
        probabilities = None if all(item is None for item in raw) else [
            item if item is not None else 0.0 for item in raw
        ]
        states = [
            (self.payoffs.item(rows + 1, column).text().strip() or matrix.state_names[column])
            for column in range(columns)
        ]
        updated = PayoffMatrix(
            list(matrix.alternative_ids),
            states,
            values,
            self.kind.currentData(),
            probabilities,
        )
        if updated != matrix:
            self.service.set_payoff_matrix(updated)

    def _save_alpha(self) -> None:
        self.service.set_method_config(
            MethodConfig("hurwicz", params={"alpha": self.alpha.value() / 100})
        )

    def evaluate(self) -> None:
        """Applique les critères de décision."""
        try:
            self.service.evaluate_uncertainty()
        except ValidationBlocked as error:
            clear_layout(self.results_area)
            for issue in error.issues:
                self.results_area.addWidget(Banner(self.context, "error", issue.message))
            return
        except ValueError as error:
            self.shell.show_error(error)
            return
        self._fill_results()

    def _fill_results(self) -> None:
        clear_layout(self.results_area)
        report = self.service.uncertainty
        if report is None:
            return
        names = {item.id: item.name for item in self.service.project.alternatives}
        items = list(report.criteria) + ([report.expected] if report.expected else [])
        for item in items:
            row = QHBoxLayout()
            title = label(item.label, "body-strong")
            title.setFixedWidth(110)
            best = item.chosen[0]
            index = item.alternative_ids.index(best)
            value = label(format_number(round(item.values[index], 3)), "small")
            chosen = label(", ".join(names[key] for key in item.chosen))
            row.addWidget(title)
            row.addWidget(value, 1)
            row.addWidget(chosen)
            self.results_area.addLayout(row)
        if report.perfect_information is not None:
            self.results_area.addWidget(
                InfoNote(
                    self.context,
                    "Valeur espérée de l'information parfaite (EVPI) : "
                    f"{format_number(round(report.perfect_information, 3))}.",
                )
            )

    # Arbre

    def _build_tree(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(16)
        toolbar = [
            button(
                self.context,
                _NODE_LABELS[kind],
                "ghost",
                icon,
                "sm",
                lambda chosen=kind: self.add_node(chosen),
            )
            for kind, icon in (
                (NodeKind.DECISION, "square"),
                (NodeKind.CHANCE, "circle"),
                (NodeKind.TERMINAL, "triangle"),
            )
        ]
        delete = button(self.context, "Supprimer", "ghost", "trash-2", "sm", self.remove_node)
        solve = button(self.context, "Résoudre", "primary", "play", "sm", self.solve)
        canvas_card = Card("Arbre de décision")
        actions = QHBoxLayout()
        actions.setSpacing(4)
        for widget in (*toolbar, delete):
            actions.addWidget(widget)
        actions.addStretch(1)
        actions.addWidget(solve)
        canvas_card.body.addLayout(actions)
        self.canvas = TreeCanvas(self.context)
        canvas_card.body.addWidget(self.canvas, 1)
        self.tree_message = QVBoxLayout()
        canvas_card.body.addLayout(self.tree_message)
        layout.addWidget(canvas_card, 1)

        panel = Card("Propriétés du nœud")
        panel.setFixedWidth(320)
        self.nodes = QTreeWidget()
        self.nodes.setHeaderHidden(True)
        self.nodes.setMinimumHeight(180)
        self.nodes.currentItemChanged.connect(lambda *_: self._show_node())
        panel.body.addWidget(self.nodes)
        self.node_label = QLineEdit()
        self.node_payoff = QLineEdit()
        self.node_probability = QDoubleSpinBox()
        self.node_probability.setRange(-1, 2)
        self.node_probability.setDecimals(3)
        self.node_probability.setSingleStep(0.05)
        panel.body.addWidget(Field("Libellé", self.node_label))
        panel.body.addWidget(Field("Gain (nœud terminal)", self.node_payoff))
        panel.body.addWidget(Field("Probabilité de la branche", self.node_probability))
        panel.body.addWidget(button(self.context, "Enregistrer le nœud", on_click=self.save_node))
        self.tree_value = label("", "h2")
        panel.body.addWidget(self.tree_value)
        panel.body.addStretch(1)
        layout.addWidget(panel)
        return page

    def _tree(self) -> DecisionTree:
        return self.service.project.decision_tree or DecisionTree()

    def _selected_node(self) -> Node | None:
        item = self.nodes.currentItem()
        if item is None:
            return None
        wanted = item.data(0, Qt.ItemDataRole.UserRole)
        return next((node for node in self._tree().nodes() if node.id == wanted), None)

    def _next_node_id(self, tree: DecisionTree) -> str:
        numbers = [int(node.id[1:]) for node in tree.nodes() if node.id[1:].isdigit()]
        return f"N{max(numbers, default=0) + 1}"

    def add_node(self, kind: NodeKind) -> None:
        """Ajoute un nœud sous le nœud sélectionné, ou crée la racine."""
        tree = self._tree()
        node = Node(self._next_node_id(tree), kind, _NODE_LABELS[kind])
        parent = self._selected_node()
        if tree.root is None:
            tree = DecisionTree(node)
        elif parent is None or parent.kind is NodeKind.TERMINAL:
            self.shell.show_message(
                "Sélectionnez un nœud de décision ou de hasard", kind="info"
            )
            return
        else:
            parent.children.append(node)
        self.service.set_decision_tree(tree)

    def remove_node(self) -> None:
        """Supprime le nœud sélectionné et ses branches."""
        tree = self._tree()
        selected = self._selected_node()
        if selected is None:
            return
        if tree.root is not None and tree.root.id == selected.id:
            self.service.set_decision_tree(DecisionTree())
            return
        for node in tree.nodes():
            if selected in node.children:
                node.children.remove(selected)
                break
        self.service.set_decision_tree(tree)

    def save_node(self) -> None:
        """Enregistre les propriétés du nœud sélectionné."""
        node = self._selected_node()
        if node is None:
            return
        node.label = self.node_label.text().strip()
        node.payoff = parse_french(self.node_payoff.text())
        probability = self.node_probability.value()
        node.probability = None if math.isclose(probability, -1) else probability
        self.service.set_decision_tree(self._tree())

    def solve(self) -> None:
        """Résout l'arbre par induction arrière."""
        clear_layout(self.tree_message)
        try:
            solution = self.service.solve_tree()
        except ValidationBlocked as error:
            for issue in error.issues:
                self.tree_message.addWidget(Banner(self.context, "error", issue.message))
            return
        except ValueError as error:
            self.shell.show_error(error)
            return
        self.tree_value.setText(f"Valeur espérée : {format_number(round(solution.value, 3))}")
        self._draw_tree()

    def _show_node(self) -> None:
        node = self._selected_node()
        if node is None:
            return
        self.node_label.setText(node.label)
        self.node_payoff.setText("" if node.payoff is None else format_number(node.payoff))
        self.node_probability.setValue(-1 if node.probability is None else node.probability)

    def _fill_nodes(self) -> None:
        selected = self.nodes.currentItem()
        wanted = selected.data(0, Qt.ItemDataRole.UserRole) if selected else None
        self.nodes.blockSignals(True)
        self.nodes.clear()
        root = self._tree().root
        target = None

        def add(node: Node, parent: QTreeWidgetItem | QTreeWidget) -> QTreeWidgetItem:
            nonlocal target
            item = QTreeWidgetItem(parent, [f"{_NODE_LABELS[node.kind]} · {node.label or node.id}"])
            item.setData(0, Qt.ItemDataRole.UserRole, node.id)
            if node.id == wanted:
                target = item
            for child in node.children:
                add(child, item)
            return item

        if root is not None:
            top = add(root, self.nodes)
            self.nodes.expandAll()
            self.nodes.setCurrentItem(target or top)
        self.nodes.blockSignals(False)
        self._show_node()

    def _draw_tree(self) -> None:
        solution = self.service.tree_solution
        self.canvas.draw(
            self.service.project.decision_tree,
            solution.optimal_nodes if solution else (),
            solution.node_values if solution else {},
        )

    # Mise à jour

    def refresh(self) -> None:
        self.header.subtitle.setText(
            "Comparez les alternatives selon plusieurs états de la nature, avec ou sans "
            "probabilités."
        )
        if self.tabs.currentIndex() == 0:
            self._fill_matrix()
            self.alpha.blockSignals(True)
            self.alpha.setValue(round(self.service.hurwicz_alpha() * 100))
            self.alpha.blockSignals(False)
            self.alpha_value.setText(f"α = {format_fixed(self.service.hurwicz_alpha())}")
            self._fill_results()
        else:
            self._fill_nodes()
            self._draw_tree()
