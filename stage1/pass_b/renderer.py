"""Canonical obligation string renderer."""
from __future__ import annotations

from ..models import SlotSchema

_MODAL_WORDS = {"shall", "shall not", "should", "should not",
                "will", "will not", "must", "must not", "may", "may not"}


class CanonicalStringRenderer:
    """
    Assembles slot fields into the canonical string:
      [scope] [condition] <subject> <modal> [timing] <action_verb> [obj] [constraint]

    Empty optional slots are omitted entirely (no 'None' in output).
    The modal is kept in the output string and stripped from the action field
    to avoid duplication (e.g. "shall shall increase" → "shall increase").
    """

    def render(self, slots: SlotSchema, modal: str) -> str:
        parts: list[str] = []

        if slots.scope:
            parts.append(f"[{slots.scope.strip()}]")
        if slots.condition:
            parts.append(f"[{slots.condition.strip()}]")

        parts.append(slots.subject or "THE_SYSTEM")
        parts.append(modal)

        if slots.timing:
            parts.append(slots.timing.strip())

        if slots.action:
            verb_only = self._strip_modal_prefix(slots.action, modal)
            if verb_only:
                parts.append(verb_only)

        if slots.obj:
            parts.append(slots.obj.strip())
        if slots.constraint:
            parts.append(slots.constraint.strip())

        return " ".join(p for p in parts if p)

    @staticmethod
    def _strip_modal_prefix(action: str, modal: str) -> str:
        """Remove leading modal words from action to avoid "shall shall …"."""
        modal_words = set(modal.lower().split())
        words = action.strip().split()
        while words and words[0].lower() in modal_words:
            words.pop(0)
        return " ".join(words)
