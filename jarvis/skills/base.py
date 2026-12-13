"""Contrat des compétences. Une compétence est une fonction Python fixe, jamais du code généré."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SkillResult:
    ok: bool
    message: str


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    handler: Callable[..., SkillResult]
    requires_confirmation: bool = False


@dataclass
class SkillRegistry:
    _skills: dict[str, Skill] = field(default_factory=dict)

    def register(self, skill: Skill) -> None:
        if skill.name in self._skills:
            raise ValueError(f"Compétence déjà enregistrée : {skill.name}")
        self._skills[skill.name] = skill

    def get(self, name: str) -> Skill:
        try:
            return self._skills[name]
        except KeyError as exc:
            raise KeyError(f"Compétence inconnue : {name}") from exc

    def names(self) -> list[str]:
        return sorted(self._skills)

    def run(self, name: str, **kwargs: Any) -> SkillResult:
        skill = self.get(name)
        try:
            return skill.handler(**kwargs)
        except TypeError as exc:  # mauvais arguments : message clair, pas de trace
            return SkillResult(False, f"Arguments invalides pour {name} : {exc}")
        except OSError as exc:
            return SkillResult(False, f"Échec de « {name} » : {exc}")
