"""Tiny demo of the config template.

Importing the ``config`` package does all the work: it locates (or creates)
the user config file, layers env vars on top, and produces typed objects.
"""

from config import cfg, reference_cfg


def main() -> None:
    print(f"App:      {cfg.app.name}  (log_level={cfg.app.log_level})")
    print(
        f"Database: {cfg.database.username}@{cfg.database.host}:{cfg.database.port}"
    )
    print(f"Status:   {reference_cfg.endpoints.status}")
    print(f"Retries:  {reference_cfg.limits.max_retries}")


if __name__ == "__main__":
    main()
