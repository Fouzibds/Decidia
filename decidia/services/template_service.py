"""Modèles de projets prêts à l'emploi."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

from decidia.models import DecisionProject
from decidia.services.project_repository import PROJECT_EXTENSION, ProjectRepository

TEMPLATE_DIRECTORY: Final = Path(__file__).resolve().parent.parent / "templates"


@dataclass(frozen=True, slots=True)
class TemplateInfo:
    """Modèle proposé à l'utilisateur."""

    key: str
    name: str
    description: str
    alternative_label: str


class TemplateService:
    """Liste les fichiers de ``templates/`` et en crée des copies."""

    def __init__(
        self,
        repository: ProjectRepository | None = None,
        directory: Path = TEMPLATE_DIRECTORY,
    ) -> None:
        self._repository = repository or ProjectRepository()
        self._directory = directory

    def list_templates(self) -> list[TemplateInfo]:
        """Renvoie les modèles disponibles."""
        templates = []
        for path in sorted(self._directory.glob(f"*{PROJECT_EXTENSION}")):
            project = self._repository.load(path)
            key = path.name.removesuffix(PROJECT_EXTENSION)
            templates.append(
                TemplateInfo(key, project.name, project.description, project.alternative_label)
            )
        return templates

    def instantiate(self, key: str) -> DecisionProject:
        """Crée un nouveau projet à partir d'un modèle."""
        project = self._repository.load(self._directory / f"{key}{PROJECT_EXTENSION}")
        project.reset_identity()
        return project
