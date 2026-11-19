"""Backend authorization independent of the model and terminal UI."""
from dataclasses import dataclass
from enum import Enum


class Permission(str, Enum):
    SAFE = "SAFE"
    CONFIRM = "CONFIRM"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class Source:
    """Origin supplied by the caller, never inferred from model output."""
    name: str = "direct user message"
    untrusted: bool = False


def required_permission(level: Permission, source: Source) -> Permission:
    """BLOCKED is terminal; untrusted data elevates SAFE to CONFIRM."""
    if level == Permission.BLOCKED:
        return level
    return Permission.CONFIRM if source.untrusted else level
