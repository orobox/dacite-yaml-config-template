"""YAML + dacite config loader.

Loads a user-editable YAML config (creating it from bundled defaults on
first run, prompting for any placeholder fields that aren't satisfied by
env vars), applies env-var overrides, and exposes typed dataclasses.

To reuse this in another project, edit the two CUSTOMIZE blocks below.
The plumbing underneath shouldn't need to change.
"""

from __future__ import annotations

import getpass
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import dacite
import yaml

# ---------------------------------------------------------------------------
# CUSTOMIZE 1/2: identifiers, file names, env overrides, first-run prompts
# ---------------------------------------------------------------------------

# User config dir: ~/.config/<APP_NAME>/
APP_NAME = "myapp"

# Prefix for env vars read by this module.
ENV_PREFIX = "MYAPP"

# USER_CONFIG_FNAME is created on first run from DEFAULT_CONFIG_FNAME.
# REFERENCE_CONFIG_FNAME is package-only and never user-overridable.
USER_CONFIG_FNAME = "config.yml"
DEFAULT_CONFIG_FNAME = "default_config.yml"
REFERENCE_CONFIG_FNAME = "reference.yml"

# Token used in the default YAML to mark fields that must be set per install.
# Any field still equal to this after env overrides will trigger a prompt
# on first run.
PLACEHOLDER_TOKEN = "<REPLACE_ME>"

# If set, points directly at the user config file (skips the XDG search).
CONFIG_PATH_ENV = f"{ENV_PREFIX}_CONFIG_PATH"

# dotted YAML path -> env var. Applied after the user file is loaded.
ENV_OVERRIDES: dict[str, str] = {
    "database.host": f"{ENV_PREFIX}_DB_HOST",
    "database.username": f"{ENV_PREFIX}_DB_USERNAME",
    "database.password": f"{ENV_PREFIX}_DB_PASSWORD",
    "app.log_level": f"{ENV_PREFIX}_LOG_LEVEL",
}

# (dotted_path, label, secret). Only prompted on first run, and only if the
# field still equals PLACEHOLDER_TOKEN after env overrides.
FIRST_RUN_PROMPTS: list[tuple[str, str, bool]] = [
    ("database.username", "Database username", False),
    ("database.password", "Database password", True),
]


# ---------------------------------------------------------------------------
# CUSTOMIZE 2/2: typed config schema (dacite dataclasses)
# ---------------------------------------------------------------------------

@dataclass
class AppConfig:
    name: str
    log_level: str


@dataclass
class DatabaseConfig:
    host: str
    port: int
    username: str
    password: str


@dataclass
class Config:
    """Shape of the user config file."""

    app: AppConfig
    database: DatabaseConfig


@dataclass
class ReferenceEndpoints:
    status: str
    metrics: str


@dataclass
class ReferenceLimits:
    max_retries: int
    timeout_seconds: int


@dataclass
class ReferenceConfig:
    """Shape of the package-only reference file."""

    endpoints: ReferenceEndpoints
    limits: ReferenceLimits


# Tune as needed, e.g. cast=[SomeEnum] or type_hooks={Path: Path}.
DACITE_CONFIG = dacite.Config(cast=[], type_hooks={})


# ---------------------------------------------------------------------------
# Generic plumbing
# ---------------------------------------------------------------------------

def _package_dir() -> Path:
    return Path(__file__).parent


def _user_config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_NAME


def _resolve_user_config_path(fname: str) -> Path:
    override = os.environ.get(CONFIG_PATH_ENV)
    if override:
        return Path(override)
    return _user_config_dir() / fname


def _get_by_path(data: dict, dotted: str) -> Any:
    cur: Any = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _set_by_path(data: dict, dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    cur = data
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def _read_yaml(path: Path) -> dict:
    with path.open("rt", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _write_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wt", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False)


def _merge_missing_defaults(user: dict, defaults: dict) -> dict:
    merged = dict(defaults)
    for key, value in user.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_missing_defaults(value, merged[key])
        else:
            merged[key] = value
    return merged


def _apply_env_overrides(data: dict) -> dict:
    for dotted, env_var in ENV_OVERRIDES.items():
        value = os.environ.get(env_var)
        if value is not None:
            _set_by_path(data, dotted, value)
    return data


def _prompt_for_placeholders(data: dict) -> dict:
    for dotted, label, secret in FIRST_RUN_PROMPTS:
        if _get_by_path(data, dotted) != PLACEHOLDER_TOKEN:
            continue
        prompt = f"{label}: "
        value = getpass.getpass(prompt) if secret else input(prompt)
        _set_by_path(data, dotted, value)
    return data


def _create_user_config(target: Path) -> None:
    data = _read_yaml(_package_dir() / DEFAULT_CONFIG_FNAME)
    data = _apply_env_overrides(data)
    data = _prompt_for_placeholders(data)
    _write_yaml(target, data)


def _load_layered_config() -> dict:
    defaults = _read_yaml(_package_dir() / DEFAULT_CONFIG_FNAME)

    user_path = _resolve_user_config_path(USER_CONFIG_FNAME)
    if not user_path.exists():
        # Allow shipping a pre-baked user config inside the package itself.
        package_user_path = _package_dir() / USER_CONFIG_FNAME
        if package_user_path.exists():
            user_path = package_user_path
        else:
            _create_user_config(user_path)

    user_data = _read_yaml(user_path)
    merged = _merge_missing_defaults(user_data, defaults)
    return _apply_env_overrides(merged)


def _load_reference_config() -> dict:
    return _read_yaml(_package_dir() / REFERENCE_CONFIG_FNAME)


# ---------------------------------------------------------------------------
# Public config objects
# ---------------------------------------------------------------------------

cfg: Config = dacite.from_dict(
    data_class=Config,
    data=_load_layered_config(),
    config=DACITE_CONFIG,
)

reference_cfg: ReferenceConfig = dacite.from_dict(
    data_class=ReferenceConfig,
    data=_load_reference_config(),
    config=DACITE_CONFIG,
)
