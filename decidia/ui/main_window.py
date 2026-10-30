"""Fenêtre principale : barre latérale, barre supérieure, écrans et barre d'état."""

from __future__ import annotations

import logging
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Final

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDragEnterEvent,
    QDropEvent,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from decidia.core.errors import ComputationError
from decidia.services import (
    NoProjectResults,
    PROJECT_EXTENSION,
    ProcessTracker,
    ProjectFormatError,
    ProjectService,
    ValidationBlocked,
)
from decidia.ui.context import AppContext, RecentProjects, ServiceBridge
from decidia.ui.screens.alternatives import AlternativesScreen
from decidia.ui.screens.analysis import AnalysisScreen
from decidia.ui.screens.base import Screen
from decidia.ui.screens.criteria import CriteriaScreen
from decidia.ui.screens.home import HomeScreen
from decidia.ui.screens.matrix import MatrixScreen
from decidia.ui.screens.methods import MethodsScreen
from decidia.ui.screens.project import ProjectScreen
from decidia.ui.screens.report import ReportScreen
from decidia.ui.screens.results import ResultsScreen
from decidia.ui.screens.uncertainty import UncertaintyScreen
from decidia.ui.text import plural, pluralize
from decidia.ui.theme.manager import ThemeManager
from decidia.ui.widgets.common import Segmented, button, icon_label, label, set_style_property
from decidia.ui.widgets.sidebar import Sidebar

logger = logging.getLogger(__name__)

AUTOSAVE_INTERVAL_MS: Final = 120_000
_TOAST_DURATION_MS: Final = 4000
_PROJECT_FILTER: Final = f"Projets Decidia (*{PROJECT_EXTENSION})"
_APP_LABEL: Final = "Decidia 1.0"
_EXPECTED_ERRORS: Final = (
    ProjectFormatError,
    ValidationBlocked,
    NoProjectResults,
    ComputationError,
    ValueError,
    OSError,
)


_THEME_CHOICES = {"light": ("sun", "Thème clair"), "dark": ("moon", "Thème sombre")}
_THEME_BUTTON_WIDTH = 40


class TopBar(QFrame):
    """Titre du projet, annuler, rétablir, enregistrer et thème."""

    def __init__(self, context: AppContext, window: MainWindow) -> None:
        super().__init__()
        self.setObjectName("TopBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(32, 0, 16, 0)
        layout.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        first = QHBoxLayout()
        first.setSpacing(10)
        self.title = label("Accueil")
        self.title.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.dirty = label("Non enregistré", "small")
        first.addWidget(self.title)
        first.addWidget(self.dirty)
        first.addStretch(1)
        self.subtitle = label("Aucun projet ouvert", "small")
        texts.addLayout(first)
        texts.addWidget(self.subtitle)
        layout.addLayout(texts, 1)
        self.undo = button(
            context, "", "icon", "undo-2", on_click=context.service.undo, tooltip="Annuler (Ctrl+Z)"
        )
        self.redo = button(
            context, "", "icon", "redo-2", on_click=context.service.redo, tooltip="Rétablir (Ctrl+Y)"
        )
        self.save = button(
            context, "Enregistrer", icon="save", on_click=window.save, tooltip="Ctrl+S"
        )
        self._theme_manager = context.theme
        self.theme = Segmented([(key, "") for key in _THEME_CHOICES], context.theme.theme)
        for key, (_, tooltip) in _THEME_CHOICES.items():
            item = self.theme.buttons[key]
            item.setFixedWidth(_THEME_BUTTON_WIDTH)
            item.setToolTip(tooltip)
            item.setAccessibleName(tooltip)
        self._show_theme(context.theme.theme)
        self.theme.selected.connect(context.theme.apply)
        context.theme.changed.connect(self._show_theme)
        for widget in (self.undo, self.redo, self.save, self.theme):
            layout.addWidget(widget)

    def _show_theme(self, theme: str) -> None:
        """Coche le thème actif et met son icône en avant."""
        self.theme.set_current(theme)
        for key, (icon, _) in _THEME_CHOICES.items():
            token = "color.text.primary" if key == theme else "color.text.muted"
            self._theme_manager.set_icon(self.theme.buttons[key], icon, token)


class MainWindow(QMainWindow):
    """Assemble les écrans et applique les règles d'accès aux étapes."""

    def __init__(
        self,
        service: ProjectService | None = None,
        theme: ThemeManager | None = None,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Decidia")
        self.resize(1440, 900)
        self.setMinimumSize(1280, 720)
        self.setAcceptDrops(True)
        self.service = service or ProjectService()
        self.theme_manager = theme or ThemeManager()
        self._settings = settings or QSettings("Decidia", "Decidia")
        self.context = AppContext(
            self.service,
            self.theme_manager,
            ServiceBridge(self.service),
            RecentProjects(self._settings),
        )
        self.context.shell = self
        self.tracker = ProcessTracker(self.service)
        self._current = 0
        self._last_save: datetime | None = None
        self._activity = ""

        self.sidebar = Sidebar(self.context)
        self.sidebar.navigated.connect(self.navigate)
        self.top_bar = TopBar(self.context, self)
        self.stack = QStackedWidget()
        self.screens: dict[int, Screen] = {
            0: HomeScreen(self.context),
            1: ProjectScreen(self.context),
            2: AlternativesScreen(self.context),
            3: CriteriaScreen(self.context),
            4: MatrixScreen(self.context),
            5: MethodsScreen(self.context),
            6: ResultsScreen(self.context),
            7: AnalysisScreen(self.context),
            8: ReportScreen(self.context),
            9: UncertaintyScreen(self.context),
        }
        for screen in self.screens.values():
            self.stack.addWidget(screen)

        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.top_bar)
        column.addWidget(self.stack, 1)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.sidebar)
        row.addLayout(column, 1)
        central = QWidget()
        central.setObjectName("Page")
        central.setLayout(row)
        self.setCentralWidget(central)
        self._build_status_bar()
        self._build_menu()
        self._build_shortcuts()
        self._toast = self._build_toast()

        bridge = self.context.bridge
        bridge.project_changed.connect(self._on_project_changed)
        bridge.data_changed.connect(self._schedule_refresh)
        bridge.validation_changed.connect(self._schedule_refresh)
        bridge.results_changed.connect(self._schedule_refresh)
        self.theme_manager.changed.connect(lambda _: self.refresh_all())
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(0)
        self._refresh_timer.timeout.connect(self.refresh_all)
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(AUTOSAVE_INTERVAL_MS)
        self._autosave_timer.timeout.connect(self.autosave)
        self._autosave_timer.start()
        self.refresh_all()

    # Construction

    def _build_status_bar(self) -> None:
        bar = QStatusBar()
        bar.setSizeGripEnabled(False)
        self.setStatusBar(bar)
        theme = self.theme_manager
        self.status_project = label("Aucun projet ouvert")
        self.status_errors = QPushButton()
        self.status_errors.setProperty("variant", "ghost")
        self.status_errors.setProperty("size", "sm")
        self.status_errors.setMaximumHeight(24)
        self.status_errors.setMinimumHeight(20)
        self.status_errors.clicked.connect(lambda: self.navigate(4))
        self.status_warnings = label("")
        self.status_info = label(_APP_LABEL)
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(12)
        layout.addWidget(icon_label(theme, "folder-open", "color.text.muted", 14))
        layout.addWidget(self.status_project)
        layout.addWidget(self.status_errors)
        layout.addWidget(self.status_warnings)
        layout.addStretch(1)
        layout.addWidget(icon_label(theme, "clock", "color.text.muted", 14))
        layout.addWidget(self.status_info)
        bar.addWidget(holder, 1)

    def _build_menu(self) -> None:
        menu = self.menuBar()
        file_menu = menu.addMenu("&Fichier")
        self._action(file_menu, "Nouveau", "Ctrl+N", self.new_project)
        self._action(file_menu, "Ouvrir…", "Ctrl+O", self.open_project_dialog)
        self._action(file_menu, "Enregistrer", "Ctrl+S", self.save)
        self._action(file_menu, "Enregistrer sous…", "Ctrl+Shift+S", self.save_as)
        self._action(file_menu, "Fermer le projet", "", self.close_project)
        file_menu.addSeparator()
        self._action(file_menu, "Quitter", "", self.close)
        edit_menu = menu.addMenu("É&dition")
        self._action(edit_menu, "Annuler", "Ctrl+Z", self.service.undo)
        self._action(edit_menu, "Rétablir", "Ctrl+Y", self.service.redo)
        compute_menu = menu.addMenu("&Calcul")
        self._action(compute_menu, "Revérifier les données", "F5", self.refresh_all)
        self._action(compute_menu, "Méthodes…", "", lambda: self.navigate(5))
        self._action(compute_menu, "Incertitude et risque…", "", lambda: self.navigate(9))
        help_menu = menu.addMenu("&Aide")
        self._action(help_menu, "À propos de Decidia", "", self._about)

    def _action(self, menu: object, text: str, shortcut: str, handler: object) -> QAction:
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(lambda: handler())
        menu.addAction(action)
        return action

    def _build_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+B"), self, self.sidebar.toggle_collapsed)

    def _build_toast(self) -> QFrame:
        toast = QFrame(self)
        toast.setProperty("role", "card")
        layout = QHBoxLayout(toast)
        layout.setContentsMargins(14, 10, 14, 10)
        self._toast_title = label("", "body-strong")
        self._toast_detail = label("", "small")
        layout.addWidget(self._toast_title)
        layout.addWidget(self._toast_detail)
        toast.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(toast.hide)
        return toast

    # Navigation

    def navigate(self, step: int) -> None:
        """Affiche un écran ; une étape verrouillée reste inaccessible."""
        statuses = self.tracker.statuses()
        if step != 0 and not statuses[step].is_open:
            return
        self._current = step
        self.stack.setCurrentWidget(self.screens[step])
        self.refresh_all()

    @property
    def current_step(self) -> int:
        """Numéro de l'écran affiché."""
        return self._current

    def _schedule_refresh(self) -> None:
        self._refresh_timer.start()

    def refresh_all(self) -> None:
        """Met à jour l'écran affiché et la coquille."""
        statuses = self.tracker.statuses()
        if self._current != 0 and not statuses[self._current].is_open:
            self._current = 4 if statuses[4].is_open else 0
            self.stack.setCurrentWidget(self.screens[self._current])
        project = self.service.project
        self.sidebar.refresh(
            statuses,
            self._current,
            plural(project.alternative_label),
            f"{self.tracker.validated_count(statuses)} / 8 validées" if self.service.is_open else "",
        )
        self._refresh_top_bar()
        self._refresh_status_bar()
        self.screens[self._current].refresh()

    def _refresh_top_bar(self) -> None:
        bar = self.top_bar
        service = self.service
        if service.is_open:
            bar.title.setText(service.project.name or "Nouveau projet")
            bar.subtitle.setText(str(service.path) if service.path else "Projet non enregistré")
        else:
            bar.title.setText("Accueil")
            bar.subtitle.setText("Aucun projet ouvert")
        bar.dirty.setVisible(service.is_dirty)
        bar.undo.setEnabled(service.can_undo)
        bar.redo.setEnabled(service.can_redo)
        bar.save.setEnabled(service.is_open)

    def _refresh_status_bar(self) -> None:
        service = self.service
        if not service.is_open:
            self.status_project.setText("Aucun projet ouvert")
            self.status_errors.hide()
            self.status_warnings.hide()
            self.status_info.setText(self._activity or _APP_LABEL)
            return
        self.status_project.setText(service.project.name or "Nouveau projet")
        blocking = service.validation.blocking_for()
        warnings = service.validation.warnings
        self.status_errors.show()
        self.status_errors.setText(
            pluralize(len(blocking), "erreur") if blocking else "Aucune erreur"
        )
        self.theme_manager.set_icon(
            self.status_errors,
            "circle-x" if blocking else "circle-check",
            "color.status.error.fg" if blocking else "color.status.success.fg",
            14,
        )
        self.status_warnings.setVisible(bool(warnings))
        self.status_warnings.setText(pluralize(len(warnings), "avertissement"))
        set_style_property(self.status_warnings, "state", "warning")
        saved = (
            f"Dernière sauvegarde : aujourd'hui à {self._last_save:%H:%M}"
            if self._last_save
            else "Pas encore enregistré"
        )
        self.status_info.setText(self._activity or saved)

    def _on_project_changed(self) -> None:
        self._last_save = None
        self._current = 1 if self.service.is_open else 0
        self.stack.setCurrentWidget(self.screens[self._current])
        self._schedule_refresh()

    # Fichiers

    def new_project(self) -> None:
        """Crée un projet vide."""
        if self._confirm_discard():
            self.service.new_project()
            self.navigate(1)

    def open_project_dialog(self) -> None:
        """Propose d'ouvrir un fichier."""
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Ouvrir un projet", "", _PROJECT_FILTER)
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> None:
        """Ouvre un fichier de projet."""
        try:
            self.service.open_project(path)
        except _EXPECTED_ERRORS as error:
            self.show_error(error)
            return
        self.context.recent.add(path)
        self.navigate(1)

    def save(self) -> bool:
        """Enregistre le projet, en demandant un fichier si besoin."""
        if not self.service.is_open:
            return False
        if self.service.path is None:
            return self.save_as()
        return self._write(None)

    def save_as(self) -> bool:
        """Enregistre le projet sous un autre fichier."""
        if not self.service.is_open:
            return False
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Enregistrer le projet",
            self.service.project.name or "projet",
            _PROJECT_FILTER,
        )
        return self._write(path) if path else False

    def _write(self, path: str | None) -> bool:
        focused = QApplication.focusWidget()
        if focused is not None:
            focused.clearFocus()
        try:
            target = self.service.save_project(path)
        except _EXPECTED_ERRORS as error:
            self.show_error(error)
            return False
        self._last_save = datetime.now()
        self.context.recent.add(str(target))
        self.show_message("Projet enregistré", target.name)
        self.refresh_all()
        return True

    def close_project(self) -> None:
        """Revient à l'accueil."""
        if self._confirm_discard():
            self.service.close_project()
            self.navigate(0)

    def autosave(self) -> Path | None:
        """Copie de sécurité toutes les 2 minutes, à côté du projet ou dans le dossier temporaire."""
        if not self.service.is_open:
            return None
        path = self.service.path
        target = (
            path.with_name(f"{path.name.removesuffix(PROJECT_EXTENSION)}.autosave{PROJECT_EXTENSION}")
            if path
            else Path(tempfile.gettempdir()) / f"decidia-autosave{PROJECT_EXTENSION}"
        )
        try:
            return self.service.autosave(target)
        except OSError:
            logger.exception("Échec de l'enregistrement automatique")
            return None

    def _confirm_discard(self) -> bool:
        if not self.service.is_dirty:
            return True
        answer = QMessageBox.question(
            self,
            "Modifications non enregistrées",
            "Le projet contient des modifications non enregistrées. Enregistrer avant de continuer ?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Save:
            return self.save()
        return answer == QMessageBox.StandardButton.Discard

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - nom imposé par Qt
        if self._confirm_discard():
            self.context.shutdown()
            event.accept()
        else:
            event.ignore()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 - nom imposé par Qt
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 - nom imposé par Qt
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.endswith(PROJECT_EXTENSION) and self._confirm_discard():
                self.open_path(path)
                return

    # Messages

    def show_message(self, title: str, detail: str = "", kind: str = "success") -> None:
        """Affiche un message temporaire en bas à droite."""
        self._toast_title.setText(title)
        self._toast_detail.setText(detail)
        self._toast.adjustSize()
        self._toast.move(
            self.width() - self._toast.width() - 32,
            self.height() - self._toast.height() - 80,
        )
        self._toast.show()
        self._toast.raise_()
        self._toast_timer.start(_TOAST_DURATION_MS)
        logger.info("%s : %s %s", kind, title, detail)

    def show_error(self, error: Exception) -> None:
        """Affiche une erreur sans la masquer."""
        logger.warning("Erreur affichée : %s", error)
        self.show_message("Action impossible", str(error), "error")

    def set_activity(self, text: str) -> None:
        """Affiche une activité dans la barre d'état."""
        self._activity = text
        self._refresh_status_bar()

    def _about(self) -> None:
        QMessageBox.about(
            self,
            "À propos de Decidia",
            "Decidia : aide à la décision multicritère.\nProjet du module MOAD.",
        )
