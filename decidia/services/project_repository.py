"""Lecture et écriture des fichiers de projet ``.moad.json``."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Final

from decidia.core.validation import ValidationIssue, file_format_issue
from decidia.models import DecisionProject, ProjectCodec, SchemaError

logger = logging.getLogger(__name__)

PROJECT_EXTENSION: Final = ".moad.json"


class ProjectFormatError(Exception):
    """Fichier de projet illisible ou de mauvais format ; porte le problème E18."""

    def __init__(self, issue: ValidationIssue) -> None:
        super().__init__(issue.message)
        self.issue = issue


def _reject_constant(name: str) -> None:
    raise ValueError(f"valeur {name} interdite")


class ProjectRepository:
    """Enregistre et recharge un projet dans un fichier JSON unique."""

    def __init__(self, codec: ProjectCodec | None = None) -> None:
        self._codec = codec or ProjectCodec()

    def save(self, project: DecisionProject, path: str | Path) -> Path:
        """Écrit le projet de façon atomique et renvoie le chemin réellement utilisé.

        Le fichier existant reste intact si l'écriture échoue.
        """
        target = self._with_extension(Path(path))
        content = json.dumps(
            self._codec.encode(project),
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
        descriptor, temporary = tempfile.mkstemp(
            dir=target.parent, prefix=f".{target.stem}.", suffix=".tmp"
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(content + "\n")
            os.replace(temporary, target)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
        logger.info("Projet enregistré : %s", target)
        return target

    def load(self, path: str | Path) -> DecisionProject:
        """Charge un projet ; lève ``ProjectFormatError`` (E18) en cas d'échec."""
        source = Path(path)
        try:
            text = source.read_text(encoding="utf-8-sig")
        except OSError as error:
            raise self._failure(f"Impossible de lire {source.name} : {error.strerror}.") from error
        except UnicodeDecodeError as error:
            raise self._failure(f"{source.name} n'est pas un fichier texte UTF-8.") from error
        try:
            document = json.loads(text, parse_constant=_reject_constant)
        except json.JSONDecodeError as error:
            raise self._failure(
                f"Ligne {error.lineno} de {source.name} : JSON invalide ({error.msg}).",
                line=error.lineno,
            ) from error
        except (ValueError, RecursionError) as error:
            raise self._failure(f"{source.name} : JSON invalide ({error}).") from error
        try:
            project = self._codec.decode(document)
        except SchemaError as error:
            raise self._failure(f"{source.name} : {error}") from error
        except RecursionError as error:
            raise self._failure(f"{source.name} : structure trop profonde.") from error
        logger.info("Projet chargé : %s", source)
        return project

    @staticmethod
    def _with_extension(path: Path) -> Path:
        if path.name.endswith(PROJECT_EXTENSION):
            return path
        return path.with_name(path.name + PROJECT_EXTENSION)

    @staticmethod
    def _failure(message: str, line: int | None = None) -> ProjectFormatError:
        return ProjectFormatError(file_format_issue(message, line=line))
