"""State of the triage agent's run: what goes in, and what its hooks fill in."""
from typing import Any, Dict, List, TypedDict

from .records import Proposal


class TriageState(TypedDict, total=False):
    tenant_id: str
    kind: str                             # an ExceptionKind
    detail: str
    line: Dict[str, Any]                  # the bank line, as JSON
    candidates: List[Dict[str, Any]]      # the nearest open items, as JSON
    proposal: Proposal                    # filled by the hooks
    errors: List[str]
