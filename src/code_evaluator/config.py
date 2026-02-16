"""Configuration loading from config.yaml file."""

import logging
from pathlib import Path

from pydantic import ValidationError

from code_evaluator.types import EvaluationConfig

# Try to import yaml at module level
try:
    import yaml  # noqa: F401

    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False

logger = logging.getLogger(__name__)


def find_project_root() -> Path | None:
    """Find the project root by looking for marker files.

    Searches upward from the current directory for common project markers.

    Returns:
        Path to project root, or None if not found
    """
    cwd = Path.cwd()
    markers = {".git", "pyproject.toml", "setup.py", "setup.cfg"}

    for path in [cwd] + list(cwd.parents):
        if any((path / marker).exists() for marker in markers):
            return path

    return None


def find_config_file() -> Path | None:
    """Find the config.yaml file.

    Searches in order:
    1. Current working directory
    2. Project root (if running from within the project)

    Returns:
        Path to config file, or None if not found
    """
    # Check current directory
    cwd_config = Path.cwd() / "config.yaml"
    if cwd_config.exists():
        return cwd_config

    # Check project root
    project_root = find_project_root()
    if project_root:
        project_config = project_root / "config.yaml"
        if project_config.exists():
            return project_config

    # Fallback: check relative to module (for installed packages)
    try:
        import code_evaluator

        module_path = Path(code_evaluator.__file__).parent.parent.parent
        project_config = module_path / "config.yaml"
        if project_config.exists():
            return project_config
    except ImportError:
        pass

    return None


def _normalize_yaml_config(yaml_config: dict) -> dict:
    """Normalize YAML config structure to match EvaluationConfig fields.

    Args:
        yaml_config: Raw loaded YAML dictionary

    Returns:
        Normalized dictionary with EvaluationConfig field names
    """
    config_values: dict = {}

    # Extract models section
    if "models" in yaml_config:
        models = yaml_config["models"]
        if "default" in models:
            config_values["model"] = models["default"]
        if "api_base" in models:
            config_values["api_base"] = models["api_base"]
        if "api_key_env" in models:
            config_values["api_key_env"] = models["api_key_env"]

    # Extract evaluation section
    if "evaluation" in yaml_config:
        eval_config = yaml_config["evaluation"]
        if "threshold" in eval_config:
            config_values["threshold"] = eval_config["threshold"]
        if "max_iterations" in eval_config:
            config_values["max_iterations"] = eval_config["max_iterations"]
        if "temperature" in eval_config:
            config_values["temperature"] = eval_config["temperature"]
        if "dimensions" in eval_config:
            config_values["dimension_weights"] = eval_config["dimensions"]

    return config_values


def load_config(
    *,
    threshold: float | None = None,
    max_iterations: int | None = None,
) -> EvaluationConfig:
    """Load configuration from config.yaml file.

    Priority (highest to lowest):
    1. Explicit arguments (from CLI)
    2. config.yaml file (if exists)
    3. Python defaults (EvaluationConfig defaults)

    Args:
        threshold: Override threshold from CLI
        max_iterations: Override max iterations from CLI

    Returns:
        EvaluationConfig with all settings applied
    """
    # Start with defaults
    config_values: dict = {}

    # Load from config.yaml if exists
    config_path = find_config_file()
    if config_path and YAML_AVAILABLE:
        try:
            with config_path.open() as f:
                yaml_config = yaml.safe_load(f) or {}

            config_values = _normalize_yaml_config(yaml_config)

        except (OSError, yaml.YAMLError) as e:
            logger.warning("Could not load config file: %s", e)
    elif config_path and not YAML_AVAILABLE:
        logger.warning("config.yaml found but PyYAML is not installed")

    # Apply CLI overrides (highest priority)
    if threshold is not None:
        config_values["threshold"] = threshold
    if max_iterations is not None:
        config_values["max_iterations"] = max_iterations

    # Create config with merged values (Pydantic ignores extra fields)
    try:
        return EvaluationConfig(**config_values)
    except ValidationError as e:
        raise ValueError(f"Invalid configuration: {e}") from e
