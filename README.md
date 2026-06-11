# Dacite YAML Config Template

Reusable scaffolding for the YAML + [dacite](https://github.com/konradhalas/dacite)
config pattern. Copy `config/` into a new project, edit the two CUSTOMIZE blocks
at the top of [config/__init__.py](config/__init__.py), update the example YAML
files, and you get:

- A bundled default config copied to the user's config dir on first run.
- First-run prompts for any field whose default is the placeholder token and
  hasn't been set via an env var. Secret prompts use `getpass`.
- Env-var overrides driven by a single dict.
- Lookup order: `*_CONFIG_PATH` env override, then `$XDG_CONFIG_HOME/<app>/`
  (or `~/.config/<app>/`), then a fallback copy bundled in the package.
- Missing keys in the user's file are backfilled from the defaults, so adding
  new fields in a release won't break older installs.
- A separate read-only "reference" config that ships in the package and is
  never copied or overridden.
- Typed access via dacite dataclasses.

## Layout

```
config/
  __init__.py          # loader + public `cfg` / `reference_cfg`
  default_config.yml   # bundled defaults; seed for the user file
  reference.yml        # bundled, read-only data
main.py                # demo
```

## Re-tooling for a new project

In [config/__init__.py](config/__init__.py), only two sections should normally
need edits:

1. **Identifiers and tables**

   - `APP_NAME` — used in `~/.config/<APP_NAME>/`.
   - `ENV_PREFIX` — prefix for env vars (e.g. `MYAPP_DB_HOST`,
     `MYAPP_CONFIG_PATH`).
   - `USER_CONFIG_FNAME`, `DEFAULT_CONFIG_FNAME`, `REFERENCE_CONFIG_FNAME`.
   - `PLACEHOLDER_TOKEN` — string in the default YAML meaning "must be set per
     install" (defaults to `<REPLACE_ME>`).
   - `ENV_OVERRIDES` — `{ "dotted.yaml.path": "ENV_VAR_NAME", ... }`.
   - `FIRST_RUN_PROMPTS` — `[(dotted_path, label, secret), ...]`.

2. **Dataclass schema**

   Define dataclasses matching the YAML. Top-level `Config` mirrors
   `default_config.yml`; `ReferenceConfig` mirrors `reference.yml`.

Then update the two YAML files to match.

## Layering order

For each load of the user config, the value at a given key is the last write of:

1. Bundled `default_config.yml`.
2. The user file (created from defaults on first run if missing).
3. `ENV_OVERRIDES` env vars.

`reference.yml` is read once from the package, no layering.

## Environment variables

All derived from `ENV_PREFIX`, so renaming the prefix renames every var.

| Variable                    | Effect                                                |
| --------------------------- | ----------------------------------------------------- |
| `<PREFIX>_CONFIG_PATH`      | Use this exact path as the user config file.          |
| `XDG_CONFIG_HOME`           | Honoured for the user config directory.               |
| Anything in `ENV_OVERRIDES` | Override the corresponding dotted path after loading. |

If an env var listed in `ENV_OVERRIDES` is set during first run, the
corresponding prompt is skipped (the value is no longer the placeholder).

## Usage

```python
from config import cfg, reference_cfg

print(cfg.app.name)
print(cfg.database.host)
print(reference_cfg.endpoints.status)
```

Run the demo:

```sh
pip install -r requirements.txt
python main.py
```

On first run the package creates `~/.config/myapp/config.yml` and prompts for
any unset placeholder fields. Later runs read that file and apply env-var
overrides.
