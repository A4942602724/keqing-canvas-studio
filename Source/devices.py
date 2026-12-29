# SPDX-License-Identifier: GPL-3.0-or-later
"""Pick a Cycles backend for this background process only. No preference file is saved."""

import bpy


def select_device(scene, requested):
    scene.cycles.device = "CPU"
    candidates = ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI") if requested == "AUTO" else (requested,)
    cfg = bpy.context.preferences.addons["cycles"].preferences
    for backend in candidates:
        if backend == "CPU":
            break
        try:
            cfg.compute_device_type = backend
            cfg.refresh_devices()
            for d in cfg.devices:
                d.use = d.type == backend
            if any(d.use for d in cfg.devices):
                scene.cycles.device = "GPU"
                print("Cycles device", backend, flush=True)
                return
        except (TypeError, ValueError, RuntimeError):
            continue
    print("Cycles device CPU", flush=True)
