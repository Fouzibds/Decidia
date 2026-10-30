"""Enveloppe versionnée du document JSON d'un projet."""

from __future__ import annotations

from typing import Any, Final

from decidia.models._fields import as_mapping
from decidia.models.errors import SchemaError
from decidia.models.project import DecisionProject

FORMAT_NAME: Final = "decidia-project"
SCHEMA_VERSION: Final = 1
SUPPORTED_SCHEMA_VERSIONS: Final = frozenset({SCHEMA_VERSION})


class ProjectCodec:
    """Convertit un projet en document JSON, et inversement."""

    def encode(self, project: DecisionProject) -> dict[str, Any]:
        """Renvoie le document complet d'un projet."""
        return {
            "format": FORMAT_NAME,
            "schema_version": SCHEMA_VERSION,
            "project": project.to_dict(),
        }

    def decode(self, document: object) -> DecisionProject:
        """Reconstruit un projet ; lève ``SchemaError`` si le document est invalide."""
        envelope = as_mapping(document, "Document de projet")
        if envelope.get("format") != FORMAT_NAME:
            raise SchemaError("Ce fichier n'est pas un projet Decidia.")
        self._check_version(envelope)
        try:
            return DecisionProject.from_dict(as_mapping(envelope.get("project"), "Projet"))
        except SchemaError:
            raise
        except KeyError as error:
            raise SchemaError(f"Champ manquant : {error.args[0]}.") from error
        except (TypeError, ValueError) as error:
            raise SchemaError(f"Contenu invalide : {error}") from error

    @staticmethod
    def _check_version(envelope: Any) -> None:
        if "schema_version" not in envelope:
            raise SchemaError("Champ manquant : schema_version.")
        version = envelope["schema_version"]
        known = isinstance(version, int) and not isinstance(version, bool)
        if not known or version not in SUPPORTED_SCHEMA_VERSIONS:
            supported = ", ".join(str(item) for item in sorted(SUPPORTED_SCHEMA_VERSIONS))
            raise SchemaError(
                f"Version de schéma inconnue : {version!r} (version prise en charge : {supported})."
            )
