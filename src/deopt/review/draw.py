"""Which cases a person re-checks: a draw anyone holding the secret can replay."""

from __future__ import annotations

import hashlib
import hmac


def draw(secret: str, case_id: str, purpose: str = "review") -> float:
    """A number in [0, 1) that depends on the case identifier and nothing else.

    A keyed hash rather than a random generator: the result does not depend on the order of the
    cases, and nobody without the secret can tell in advance which invoice will be re-checked.
    """
    digest = hmac.new(secret.encode(), f"{purpose}:{case_id}".encode(), hashlib.sha256).digest()
    return int.from_bytes(digest[:6]) / 2**48
