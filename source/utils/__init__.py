"""Shared helpers for every layer.

Reconstructed: the original package marker was empty; `wait_until` and `feature_due` are the
small loops that used to be copied into builder_base, capital, collect, helperhut, obstacles,
ranked and rewards.
"""
import time


def wait_until(cond, seconds, step=1.0):
    """Poll cond() every step seconds until it is true or seconds have passed.

    cond() is called once more after the deadline, so a slow condition is still seen.
    """
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return cond()


def feature_due(cfg, key, next_run):
    """Feature toggled on and its cooldown has passed. Same one-liner in six modules."""
    return bool(cfg.get(key, False)) and time.time() >= next_run
