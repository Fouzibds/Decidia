"""Méthodes multicritères."""

from decidia.core.mcda.ahp import AHPMethod
from decidia.core.mcda.base import MCDAMethod, ParameterSpec, Scorer
from decidia.core.mcda.electre import ELECTREMethod
from decidia.core.mcda.promethee import PROMETHEEMethod
from decidia.core.mcda.saw import SAWMethod
from decidia.core.mcda.topsis import TOPSISMethod

__all__ = [
    "AHPMethod",
    "ELECTREMethod",
    "MCDAMethod",
    "PROMETHEEMethod",
    "ParameterSpec",
    "SAWMethod",
    "Scorer",
    "TOPSISMethod",
]
