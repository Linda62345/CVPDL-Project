"""Ablation switches for the shared V20/V21 rules.

Set VIEWFORCE_ABLATE to a comma-separated list of rule names to turn those rules off, e.g.
    VIEWFORCE_ABLATE=silhouette_fit,stacking python3 scripts/compile_multiscene.py ...
Default: every rule on, except DEFAULT_OFF rules, which VIEWFORCE_ENABLE turns on. Only used for ablation runs; never set per photo.
Names: coverage_gate, group_mask, stacking, support_from_contacts, lathe_generic, footprint,
       overlap_separation, silhouette_fit, metric_scale, tiny_secondary, truncated_sphere, support_material.
"""
import os

NAMES = {'coverage_gate', 'group_mask', 'stacking', 'support_from_contacts', 'lathe_generic', 'footprint',
         'overlap_separation', 'silhouette_fit', 'metric_scale', 'tiny_secondary', 'truncated_sphere', 'support_material'}


def off(name):
    if name not in NAMES:
        raise KeyError(name)
    return name in {s.strip() for s in os.environ.get('VIEWFORCE_ABLATE', '').split(',') if s.strip()}


DEFAULT_OFF = {'footprint'}  # V21 ablation: redundant once silhouette_fit runs (off: dev 17 -> 18 auto pass)


def on(name):
    """For rules that are off by default: enabled only via VIEWFORCE_ENABLE."""
    if name not in DEFAULT_OFF:
        raise KeyError(name)
    return name in {s.strip() for s in os.environ.get('VIEWFORCE_ENABLE', '').split(',') if s.strip()}


def active():
    return sorted({s.strip() for s in os.environ.get('VIEWFORCE_ABLATE', '').split(',') if s.strip()})
