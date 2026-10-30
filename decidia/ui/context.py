"""Objets partagés par les écrans : service, thème, signaux et tâches de fond."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Protocol

from PySide6.QtCore import QObject, QSettings, QThread, Signal

from decidia.services import ProjectService, ServiceEvent
from decidia.ui.theme.manager import ThemeManager

logger = logging.getLogger(__name__)

MAX_RECENT = 8
_RECENT_KEY = "recent_projects"


class ServiceBridge(QObject):
    """Traduit les événements du service en signaux Qt."""

    project_changed = Signal()
    data_changed = Signal()
    validation_changed = Signal()
    results_changed = Signal()

    def __init__(self, service: ProjectService) -> None:
        super().__init__()
        self._signals = {
            ServiceEvent.PROJECT_CHANGED: self.project_changed,
            ServiceEvent.DATA_CHANGED: self.data_changed,
            ServiceEvent.VALIDATION_CHANGED: self.validation_changed,
            ServiceEvent.RESULTS_CHANGED: self.results_changed,
        }
        service.subscribe(lambda event: self._signals[event].emit())


class Worker(QThread):
    """Exécute un calcul hors du fil de l'interface."""

    succeeded = Signal(object)
    failed = Signal(object)
    progressed = Signal(int, int)

    def __init__(self, task: Callable[[Worker], Any]) -> None:
        super().__init__()
        self._task = task
        self._cancelled = False

    def cancel(self) -> None:
        """Demande l'arrêt du calcul."""
        self._cancelled = True

    @property
    def is_cancelled(self) -> bool:
        """Indique si l'arrêt a été demandé."""
        return self._cancelled

    def run(self) -> None:
        try:
            result = self._task(self)
        except Exception as error:  # noqa: BLE001 - toute erreur doit revenir à l'interface
            logger.exception("Échec d'une tâche de fond")
            self.failed.emit(error)
        else:
            self.succeeded.emit(result)


class RecentProjects:
    """Liste des fichiers ouverts récemment, conservée dans les réglages."""

    def __init__(self, settings: QSettings) -> None:
        self._settings = settings

    def paths(self) -> list[str]:
        """Renvoie les chemins, du plus récent au plus ancien."""
        value = self._settings.value(_RECENT_KEY, [])
        if isinstance(value, str):
            return [value]
        return list(value or [])

    def add(self, path: str) -> None:
        """Place un fichier en tête de liste."""
        items = [path, *(item for item in self.paths() if item != path)]
        self._settings.setValue(_RECENT_KEY, items[:MAX_RECENT])


class Shell(Protocol):
    """Actions de la fenêtre principale, utilisées par les écrans."""

    def navigate(self, step: int) -> None:
        """Affiche un écran."""

    def open_project_dialog(self) -> None:
        """Propose d'ouvrir un fichier."""

    def show_message(self, title: str, detail: str = "", kind: str = "success") -> None:
        """Affiche un message temporaire."""

    def show_error(self, error: Exception) -> None:
        """Affiche une erreur."""

    def set_activity(self, text: str) -> None:
        """Affiche une activité dans la barre d'état ; vide pour revenir à la normale."""


class AppContext:
    """Dépendances d'un écran."""

    def __init__(
        self,
        service: ProjectService,
        theme: ThemeManager,
        bridge: ServiceBridge,
        recent: RecentProjects,
    ) -> None:
        self.service = service
        self.theme = theme
        self.bridge = bridge
        self.recent = recent
        self.shell: Shell | None = None
        self._workers: set[Worker] = set()

    def run_in_background(
        self,
        task: Callable[[Worker], Any],
        on_success: Callable[[Any], None],
        on_failure: Callable[[Exception], None],
        on_progress: Callable[[int, int], None] | None = None,
    ) -> Worker:
        """Lance une tâche ; les fonctions de retour s'exécutent dans le fil de l'interface."""
        worker = Worker(task)
        self._workers.add(worker)
        worker.succeeded.connect(on_success)
        worker.failed.connect(on_failure)
        if on_progress is not None:
            worker.progressed.connect(on_progress)
        worker.finished.connect(lambda: self._release(worker))
        worker.start()
        return worker

    def _release(self, worker: Worker) -> None:
        """Attend l'arrêt réel du fil : détruire un ``QThread`` actif interrompt le processus."""
        worker.wait()
        self._workers.discard(worker)

    def shutdown(self) -> None:
        """Arrête les tâches de fond avant la fermeture de la fenêtre."""
        for worker in list(self._workers):
            worker.cancel()
            worker.wait()

    @property
    def is_busy(self) -> bool:
        """Indique si une tâche de fond est en cours."""
        return bool(self._workers)
