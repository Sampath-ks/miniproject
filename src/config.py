"""Configuration management for Cricket Performance Analytics.

Handles path resolution, environment variables, optional .env file loading,
and directory validation using only Python's standard library.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional


def load_dotenv_file(dotenv_path: Path) -> Dict[str, str]:
    """Lightweight .env parser that does not require third-party dependencies.

    Reads simple KEY=VALUE pairs from a file and sets them into os.environ
    if they are not already set by the system environment.

    Args:
        dotenv_path: Path to the .env file.

    Returns:
        Dictionary of loaded key-value pairs.
    """
    loaded: Dict[str, str] = {}
    if not dotenv_path.is_file():
        return loaded

    try:
        content = dotenv_path.read_text(encoding="utf-8")
    except OSError:
        return loaded

    for raw_line in content.splitlines():
        line = raw_line.strip()
        # Skip empty lines and comment lines
        if not line or line.startswith("#"):
            continue

        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        # Strip surrounding matching quotes
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]

        # Do not overwrite existing environment variables set by system/shell
        if key not in os.environ:
            os.environ[key] = value
        loaded[key] = value

    return loaded


@dataclass(frozen=True)
class AppConfig:
    """Immutable application configuration with resolved paths.

    Attributes:
        project_root: The canonical root directory of the project.
        dataset_dir: Path to raw cricket JSON dataset directory.
        reports_dir: Path to directory where inspection reports are saved.
        processed_dir: Path to directory for processed data artifacts.
        default_sample_size: Default number of files to sample during inspection.
    """

    project_root: Path
    dataset_dir: Path
    reports_dir: Path
    processed_dir: Path
    default_sample_size: int

    @classmethod
    def from_env(
        cls,
        base_dir: Optional[Path] = None,
        env_file: Optional[Path] = None,
    ) -> AppConfig:
        """Construct AppConfig from environment variables and project structure.

        Args:
            base_dir: Optional project root path (defaults to repository root).
            env_file: Optional explicit path to a .env file.

        Returns:
            Configured AppConfig instance.
        """
        # Resolve project root: this file is at src/config.py -> parent.parent is project root
        root = (
            base_dir.resolve()
            if base_dir is not None
            else Path(__file__).resolve().parent.parent
        )

        # Load .env file if available (default location: <project_root>/.env)
        target_env = env_file if env_file is not None else (root / ".env")
        if target_env.exists():
            load_dotenv_file(target_env)

        # Resolve dataset directory: env var CRICKET_DATA_DIR or default data/raw
        raw_dataset_path = os.getenv("CRICKET_DATA_DIR", "data/raw")
        dataset_path = Path(raw_dataset_path)
        if not dataset_path.is_absolute():
            dataset_path = (root / dataset_path).resolve()
        else:
            dataset_path = dataset_path.resolve()

        # Resolve reports directory
        raw_reports_path = os.getenv("CRICKET_REPORTS_DIR", "reports")
        reports_path = Path(raw_reports_path)
        if not reports_path.is_absolute():
            reports_path = (root / reports_path).resolve()
        else:
            reports_path = reports_path.resolve()

        # Resolve processed data directory
        raw_processed_path = os.getenv("CRICKET_PROCESSED_DIR", "data/processed")
        processed_path = Path(raw_processed_path)
        if not processed_path.is_absolute():
            processed_path = (root / processed_path).resolve()
        else:
            processed_path = processed_path.resolve()

        # Sample size
        raw_sample = os.getenv("CRICKET_INSPECT_SAMPLE_SIZE", "50")
        try:
            sample_size = max(0, int(raw_sample))
        except ValueError:
            sample_size = 50

        return cls(
            project_root=root,
            dataset_dir=dataset_path,
            reports_dir=reports_path,
            processed_dir=processed_path,
            default_sample_size=sample_size,
        )

    def is_dataset_available(self) -> bool:
        """Check if the configured dataset directory exists and is a directory."""
        return self.dataset_dir.is_dir()

    def ensure_directories(self) -> None:
        """Ensure necessary operational directories (reports, processed) exist."""
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.processed_dir.mkdir(parents=True, exist_ok=True)

    def summary(self) -> Dict[str, str]:
        """Return a human-readable dictionary summary of active configuration."""
        return {
            "project_root": str(self.project_root),
            "dataset_dir": str(self.dataset_dir),
            "dataset_available": str(self.is_dataset_available()),
            "reports_dir": str(self.reports_dir),
            "processed_dir": str(self.processed_dir),
            "default_sample_size": str(self.default_sample_size),
        }


# Global default configuration instance
config = AppConfig.from_env()
