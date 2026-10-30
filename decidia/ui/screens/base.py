"""Classes de base des écrans."""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Callable

from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from decidia.services import ProjectService
from decidia.ui.context import AppContext, Shell
from decidia.ui.text import plural
from decidia.ui.widgets.common import StepFooter, StepHeader, button, scroll


class Screen(QWidget):
    """Écran de l'application ; ``refresh`` relit l'état du service."""

    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self.context = context

    @property
    def service(self) -> ProjectService:
        """Service de l'application."""
        return self.context.service

    @property
    def shell(self) -> Shell:
        """Fenêtre principale."""
        return self.context.shell

    @property
    def label(self) -> str:
        """Mot qui désigne une alternative dans ce projet."""
        return self.service.project.alternative_label

    @property
    def plural_label(self) -> str:
        """Pluriel de ``label``."""
        return plural(self.label)

    @abstractmethod
    def refresh(self) -> None:
        """Met l'écran à jour."""

    def guarded(self, action: Callable[[], object]) -> bool:
        """Exécute une action et affiche son erreur éventuelle."""
        try:
            action()
        except (ValueError, OSError, Exception) as error:  # noqa: BLE001
            self.shell.show_error(error)
            return False
        return True


class StepScreen(Screen):
    """Étape standard : en-tête, contenu défilant et pied."""

    def __init__(self, context: AppContext, overline: str, title: str, subtitle: str = "") -> None:
        super().__init__(context)
        self.header = StepHeader(overline, title, subtitle)
        self.footer = StepFooter(context)
        content = QWidget()
        self.body = QVBoxLayout(content)
        self.body.setContentsMargins(32, 24, 32, 24)
        self.body.setSpacing(20)
        self.body.addWidget(self.header)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(scroll(content), 1)
        layout.addWidget(self.footer)

    def back_button(self, step: int, text: str) -> QPushButton:
        """Ajoute le bouton de retour au pied."""
        widget = button(
            self.context, text, icon="arrow-left", on_click=lambda: self.shell.navigate(step)
        )
        self.footer.buttons.addWidget(widget)
        return widget

    def next_button(self, step: int, text: str, variant: str = "primary") -> QPushButton:
        """Ajoute le bouton qui fait avancer le processus."""
        widget = button(
            self.context,
            f"Continuer : {text}",
            variant,
            "arrow-right",
            on_click=lambda: self.shell.navigate(step),
        )
        self.footer.buttons.addWidget(widget)
        return widget
