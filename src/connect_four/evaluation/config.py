"""Read an evaluation config (configs/*.json) and apply the command-line overrides.

A config names the stages to run, the methods to compare and the settings of every stage.
Relative paths are read from the project folder. "database": "demo" means: build a small
database from data/demo in the output folder, so the real database is not needed.
"""

import json
from pathlib import Path

from ..database import PROJECT_ROOT
from .methods import BASE_PLAYERS, check_method, depth_of, minimax_name

STAGES = ["matches", "tournament", "puzzles", "uci", "playtest", "failures", "graphs"]
DEMO_DATABASE = "demo"


def project_path(path):
    """A path from the config: relative paths start at the project folder."""
    path = Path(path)
    return path if path.is_absolute() else PROJECT_ROOT / path


def load_config(path):
    """Read and check a config file. Returns a dictionary."""
    path = project_path(path)
    config = json.loads(path.read_text(encoding="utf-8"))
    config.setdefault("name", path.stem)
    check_config(config)
    return config


def apply_overrides(config, only=None, depths=None, games=None, openings=None, out=None):
    """Return a copy of the config with the command-line options applied.

    only: stages to run (a subset of the config's stages); depths: replace the Minimax methods;
    games: games per match-up (even, half with each starter); openings: number of openings;
    out: output folder.
    """
    config = json.loads(json.dumps(config))
    if only:
        unknown = [stage for stage in only if stage not in STAGES]
        if unknown:
            raise ValueError(f"Unknown stage(s) {unknown}. Stages: {', '.join(STAGES)}")
        config["stages"] = [stage for stage in STAGES if stage in only]
    if depths:
        others = [m for m in config["methods"] if depth_of(m) is None]
        first = next((i for i, m in enumerate(config["methods"]) if depth_of(m) is not None), len(others))
        config["methods"] = others[:first] + [minimax_name(d) for d in depths] + others[first:]
    if games is not None:
        if games < 2 or games % 2:
            raise ValueError("--games must be an even number of at least 2 (half the games each side starts).")
        config.setdefault("matches", {})["games_per_starter"] = games // 2
    if openings is not None:
        config.setdefault("tournament", {})["openings"] = openings
    if out:
        config["out"] = out
    check_config(config)
    return config


def check_config(config):
    """Raise ValueError with a clear message if the config cannot be run."""
    for key in ["out", "stages", "methods"]:
        if key not in config:
            raise ValueError(f"The config has no '{key}'.")
    unknown = [stage for stage in config["stages"] if stage not in STAGES]
    if unknown:
        raise ValueError(f"Unknown stage(s) {unknown}. Stages: {', '.join(STAGES)}")
    for method in config["methods"]:
        check_method(method)
    if len(set(config["methods"])) != len(config["methods"]):
        raise ValueError("A method is listed twice.")
    for stage in ["matches", "tournament", "puzzles", "uci"]:
        if stage in config["stages"] and stage not in config:
            raise ValueError(f"The stage '{stage}' needs a '{stage}' section in the config.")
    if "matches" in config["stages"]:
        for opponent in config["matches"]["opponents"]:
            if opponent not in BASE_PLAYERS:
                raise ValueError(f"Opponent {opponent!r} must be RandomPlayer or RulePlayer.")
    if "uci" in config["stages"] and not ("sample_file" in config["uci"] or "sample_size" in config["uci"]):
        raise ValueError("The uci section needs 'sample_file' or 'sample_size'.")
