from dataclasses import dataclass, field
from typing import Iterable

ROLE_CLEARANCE: dict[str, int] = {
    "viewer": 1,
    "engineer": 2,
    "security": 3,
    "admin": 4,
}


@dataclass(frozen=True)
class CallerIdentity:
    """Represents the authenticated caller's identity and RBAC attributes."""

    user_id: str
    roles: list[str] = field(default_factory=lambda: ["viewer"])
    clearance_level: int | None = None

    @property
    def effective_clearance(self) -> int:
        if self.clearance_level is not None:
            return self.clearance_level
        return max((ROLE_CLEARANCE.get(r, 1) for r in self.roles), default=1)


def can_access_document(
    caller: CallerIdentity,
    required_roles: Iterable[str],
    doc_clearance: int,
) -> bool:
    """Enforce least-privilege RBAC: caller must meet clearance and hold at least one required role (or be admin)."""
    if "admin" in caller.roles:
        return True
    if caller.effective_clearance < doc_clearance:
        return False
    req = set(required_roles)
    if not req:
        return True
    return bool(req.intersection(caller.roles))
