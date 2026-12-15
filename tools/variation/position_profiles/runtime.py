"""A row-local, replayable source of layouts for normal Gym resets."""
from contextlib import contextmanager
from copy import deepcopy
from functools import lru_cache
from numbers import Integral
import secrets
import sys

import numpy as np

from . import checkpoint
from .geometry import Draw, UnavailableLayout


@lru_cache(maxsize=1)
def _windows_material_context():
    # SAPIEN 3.0 constructs render materials even for physics-only URDFs.
    # Keep their Vulkan context alive across scene construction and destruction.
    import sapien
    return sapien.render.RenderSystem()


class PositionProfile:
    def _setup_sensors(self, options):
        super()._setup_sensors(options)
        if self._display_views:
            from ..display_camera import install_display_cameras
            install_display_cameras(self)

    def __init__(self, *args, **kwargs):
        self._display_views = kwargs.pop("display_views", False)
        self.profile_rows = {}
        if self.overview and (kwargs.get("num_envs", 1) != 1 or kwargs.get("sim_backend", "auto") not in
                              ("auto", "cpu", "physx_cpu")):
            raise ValueError("The desktop overview uses one CPU scene")
        self.profile_records = {}
        self._profile_streams = {}
        self._successful_step = None
        self._profile_entropy = secrets.randbits(32)
        if sys.platform == "win32" and kwargs.get("render_backend", "auto") in ("none", None):
            _windows_material_context()
        workspace = self.family_spec.workspace_mode(self.profile_stage)
        if workspace is not None:
            kwargs["position_workspace"] = workspace
        super().__init__(*args, **kwargs)

    def reset(self, seed=None, options=None):
        options = dict(options or {})
        requests = options.pop("profile_layout", None)
        requested_order = checkpoint.selected_rows(options.get("env_idx"), self.num_envs)
        indices = sorted(requested_order)
        if options.get("env_idx") is None:
            options.pop("env_idx", None)
        else:
            options["env_idx"] = indices
        if {"workspace_placement", "position_layout"} & options.keys():
            raise ValueError("Use profile_layout for a profiled environment")
        restoring = "reset_to_env_states" in options
        if restoring and requests is not None:
            raise ValueError("State restoration cannot also request a profile layout")
        if restoring:
            state_option = options["reset_to_env_states"]
            if not isinstance(state_option, dict) or state_option.get("env_states") is None:
                raise ValueError("State restoration requires env_states")
            # The SDK's physical write mask visits rows in scene order. The caller's
            # state and optional observations are batched in the caller's index order.
            order = sorted(range(len(indices)), key=requested_order.__getitem__)
            payload = dict(state_option)
            legacy = getattr(self.family_spec, "restore_batch", None)
            if legacy is not None:
                payload["env_states"] = legacy(self, payload["env_states"], requested_order)
            if not isinstance(payload["env_states"], dict):
                payload["env_states"] = checkpoint.unpack_flat(self, payload["env_states"], len(indices))
            state = payload["env_states"]
            if indices == requested_order:
                order = None
            payload["env_states"] = checkpoint.prepare_state(self, state, len(indices), order)
            if payload.get("obs") is not None:
                payload["obs"] = checkpoint.cached_observation(payload["obs"], self._last_obs, len(indices), order)
            metadata = payload.pop("profile_checkpoint", None)
            records, streams = {}, {}
            if metadata is not None:
                # Verify in the original order, before the native reset can change the scene.
                records, streams = checkpoint.verify(self, metadata, state, requested_order)
            self.profile_rows = {}
            # The SDK calls set_state_dict with this exact, already validated tree.
            self._prepared_restore = payload["env_states"]
            try:
                with self._guard_native_write(indices, resetting=True):
                    obs, info = super().reset(seed=seed, options={**options, "reset_to_env_states": payload})
            finally:
                self._prepared_restore = None
            self._discard_position_records(indices)
            for i, record in records.items():
                self._restore_profile_record(i, record, info)
            self._profile_streams.update(streams)
            if records:
                info["profile_layout"] = {str(i): deepcopy(records[i]) for i in indices}
            return obs, info
        if requests is not None and (not isinstance(requests, dict) or set(requests) != {str(i) for i in indices}):
            raise ValueError("profile_layout needs one string key per selected environment")
        seeds = None
        if seed is not None:
            seeds = np.asarray(seed).reshape(-1).tolist()
            if len(indices) != self.num_envs or len(seeds) not in (1, self.num_envs) or any(
                isinstance(s, bool) or not isinstance(s, Integral) or not 0 <= s < 2**32 for s in seeds
            ):
                raise ValueError("Reseeding requires a full reset with unsigned 32-bit integer seeds")
        streams = self._profile_streams.copy()
        rows, records = {}, {}
        for i in indices:
            base, count = streams.get(i, (self._profile_entropy, 0))
            if seeds is not None:
                base, count = seeds[0 if len(seeds) == 1 else i], 0
            rng = np.random.default_rng(np.random.SeedSequence([base, i, count, 0x504F53]))
            request = {} if requests is None else requests[str(i)]
            if isinstance(request, dict):
                unknown = request.keys() - self.family_spec.REQUEST_FIELDS
                if unknown:
                    raise ValueError(f"Unknown profile fields: {sorted(unknown)}")
            for attempt in range(1, 129):
                draw = Draw(request, rng)
                try:
                    rows[i] = self.family_spec.layout(self.profile_stage, self.profile, draw)
                    if self.overview and hasattr(self.family_spec, "overview_layout"):
                        rows[i].update(self.family_spec.overview_layout(self.profile, draw, rows[i]))
                except UnavailableLayout as exc:
                    if (request and not draw.sampled) or attempt == 128:
                        raise UnavailableLayout(f"{self.profile_stage} env {i}, seed {base}, draw {count}, "
                                                f"request {request}: {exc}", exc.code) from exc
                    continue
                draw.finish()
                break
            mode = "random" if not request else ("partial" if draw.sampled else "fixed")
            records[i] = dict(profile=self.profile, stage="overview" if self.overview else self.profile_stage,
                              mode=mode, seed=int(base), draw_index=int(count),
                              attempts=attempt, request=checkpoint.portable_request(request), coordinates=draw.applied,
                              bounds_m=draw.bounds, layout=deepcopy(rows[i]))
            streams[i] = (base, count + int(mode != "fixed"))
        native_seed = seed
        if self.num_envs == 1:
            record = records[0]
            if seeds is None:
                # Native tasks also randomize arm posture and device joints. Give a
                # later draw a reusable reset seed, including in a fresh process.
                entropy = [record["seed"], record["draw_index"], 0x41524D]
                native_seed = int(np.random.SeedSequence(entropy).generate_state(1)[0])
            else:
                native_seed = int(seeds[0])
            record["native_reset_seed"] = native_seed
        self.profile_rows = rows
        try:
            obs, info = super().reset(seed=native_seed, options=options)
        finally:
            self.profile_rows = {}
        for i in indices:
            records[i]["poses_xyz_wxyz"] = {
                k: obj.pose.raw_pose[j].detach().cpu().tolist()
                for k, (obj, j) in self.profile_objects(i).items() if obj is not None
            }
        self._successful_step = None
        self._profile_streams = streams
        for i, record in records.items():
            self._publish_profile_record(i, record, info)
        self.profile_records.update(records)
        info["profile_layout"] = {str(i): deepcopy(records[i]) for i in indices}
        return obs, info

    def step(self, action):
        result = super().step(action)
        if self.num_envs == 1 and (not self.gpu_sim_enabled or getattr(self.family_spec, "CUDA_HANDOFF", False)):
            self._successful_step = int(self.elapsed_steps.item()) if result[4]["success"].item() else None
        return result

    def _restore_profile_record(self, i, record, info):
        # Some native publishers inspect the current physical pose. Preserve the
        # original reset receipt separately from that native compatibility view.
        self._publish_profile_record(i, deepcopy(record), info)
        self.profile_records[i] = record

    def get_profile_checkpoint(self, env_idx=None):
        """Capture native state, initial position records and draw streams in the requested order."""
        return checkpoint.capture(self, env_idx)

    def set_state(self, state, env_idx=None):
        # The SDK's default flat decoder reads only rigid and articulated bodies.
        # Match the ordered native export so stage flags and goals survive too.
        if env_idx is None:
            count = self.num_envs
        else:
            count = env_idx.numel() if hasattr(env_idx, "numel") else np.size(env_idx)
        return self.set_state_dict(checkpoint.unpack_flat(self, state, count), env_idx=env_idx)

    def set_state_dict(self, state, env_idx=None):
        # A raw native state has no binding to the previous layout. A verified reset
        # or a successful physical handoff installs its own record after the write.
        selection = env_idx.tolist() if hasattr(env_idx, "tolist") else env_idx
        if isinstance(selection, Integral) and not isinstance(selection, bool):
            selection = [selection]
        selected = checkpoint.selected_rows(selection, self.num_envs)
        if state is None or state is not getattr(self, "_prepared_restore", None):
            legacy = getattr(self.family_spec, "restore_batch", None)
            if legacy is not None:
                state = legacy(self, state, selected)
            order = None
            if selected != sorted(selected):
                order = sorted(range(len(selected)), key=selected.__getitem__)
                env_idx = sorted(selected)
            state = checkpoint.prepare_state(self, state, len(selected), order)
            with self._guard_native_write(sorted(selected), resetting=False):
                result = super().set_state_dict(state, env_idx=env_idx)
            self._discard_position_records(selected)
            return result
        return super().set_state_dict(state, env_idx=env_idx)

    def _discard_position_records(self, selected):
        for i in selected:
            if self.profile_records.pop(i, None) is not None:
                self._forget_native_profile_record(i)
        self._successful_step = None

    @contextmanager
    def _guard_native_write(self, indices, resetting):
        """Recover selected native rows if an SDK write raises after changing the scene."""
        before = checkpoint.take_rows(self.get_state_dict(), indices, self.num_envs, "env_states")
        elapsed = self._elapsed_steps[indices].clone()
        mask = self.scene._reset_mask.clone()
        if resetting:
            last_obs = self._last_obs
            cached_rows = checkpoint.take_rows(last_obs, indices, self.num_envs, "obs")
            counter = self._reconfig_counter
            controller = self.agent.controller
            children = getattr(controller, "controllers", {"agent": controller}).values()
            targets = [(c, key, value[indices].clone()) for c in children
                       for key in ("_start_qpos", "_target_qpos")
                       if (value := getattr(c, key, None)) is not None]
        try:
            yield
        except Exception:
            # set_state_dict re-bases task counters against the current episode clock.
            self._elapsed_steps[indices] = elapsed
            self.scene._reset_mask = mask.clone()
            try:
                super().set_state_dict(before, env_idx=indices if len(indices) < self.num_envs else None)
                if resetting:
                    for child, key, value in targets:
                        getattr(child, key)[indices] = value
                    self._reconfig_counter = counter
                    checkpoint.restore_cached_rows(last_obs, indices, cached_rows)
                    self._last_obs = last_obs
            finally:
                self.scene._reset_mask = mask
            raise

    def transfer_to(self, receiver):
        """Transfer compatible physical channels from a completed stage into a fresh receiver."""
        from .handoff import transfer
        return transfer(self, receiver.unwrapped)
