"""Explicitly register one Cabinet & Pouring position profile and stage."""


def register(profile, stage):
    """Return the opt-in Gym ID for open, pick, cap, pour, or overview."""
    if profile == "wide":
        from .wide import register as register_stage
    elif profile == "rectangular":
        from tools.variation.cabinet_rectangles import register as register_stage
    else:
        raise ValueError("Choose 'wide' or 'rectangular'.")
    return register_stage(stage)
