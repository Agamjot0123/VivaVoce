"""VivaVoce domain logic (Spec 3 §5). Pure Python, deterministic, unit-tested."""
import secrets

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
DEMO_CODE = "VIVA-DEMO-01"


def new_viva_code() -> str:
    """Spec 3 §5.7 (D27): 'VIVA-' + 6 unambiguous characters."""
    return "VIVA-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
