"""Explicit registration for the position profiles included in this checkout."""
from importlib import import_module
from importlib.util import find_spec


_FAMILIES = ("furniture", "office", "pipette", "nut_bolt")
PROFILES = ("rectangular",)


def families():
    """Return the available families, including in a checkout of one family PR."""
    return tuple(name for name in _FAMILIES if find_spec(f"{__name__}.{name}") is not None)


def register(family, profile, stage):
    """Register the selected task or desktop overview and return its Gym ID."""
    from mani_skill.utils.registration import REGISTERED_ENVS, register_env
    from .runtime import PositionProfile

    if family not in families():
        raise ValueError(f"Position families in this checkout: {', '.join(families())}")
    if profile not in PROFILES:
        raise ValueError(f"Unknown position profile {profile!r}")
    spec = import_module(f"{__name__}.{family}")
    overview = stage == "overview"
    stage = spec.OVERVIEW if overview else stage
    # Office Long owns a native numeric stage. Do not shadow it with the task name.
    native_long = stage == "Long" and hasattr(spec, "LONG")
    if not native_long and stage not in spec.STAGES:
        raise ValueError(f"Unknown {family} stage {stage!r}; choose from {', '.join(spec.STAGES)} or overview")
    native_id = spec.LONG if native_long else spec.STAGES[stage]
    original = REGISTERED_ENVS[native_id]
    suffix = ("Overview" if overview else "") + profile.title()
    uid = native_id.replace("-Sharpa-v1", f"{suffix}-Sharpa-v1")
    if uid not in REGISTERED_ENVS:
        mixin = getattr(spec, "LONG_LAYOUT", spec.ApplyLayout) if stage == "Long" else spec.ApplyLayout
        if native_long:
            mixin = spec.ApplyLong
        cls = type(uid.split("-")[0], (PositionProfile, mixin, original.cls), {
            "profile": profile, "profile_stage": stage, "overview": overview,
            **({} if native_long else {"stage": stage}),
            "family_spec": spec, "__module__": spec.__name__,
        })
        register_env(uid, max_episode_steps=original.max_episode_steps,
                     asset_download_ids=original.asset_download_ids, **original.default_kwargs)(cls)
    return uid
