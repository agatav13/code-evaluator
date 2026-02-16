"""Configuration loading from config.yaml file."""

from pathlib import Path

from pydantic import ValidationError

from code_evaluator.types import EvaluationConfig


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

    # Check if we're in the project directory
    try:
        import code_evaluator

        module_path = Path(code_evaluator.__file__).parent.parent.parent
        project_config = module_path / "config.yaml"
        if project_config.exists():
            return project_config
    except ImportError:
        pass

    return None


def load_config(
    *,
    model: str | None = None,
    threshold: float | None = None,
    api_base: str | None = None,
    max_iterations: int | None = None,
    temperature: float | None = None,
) -> EvaluationConfig:
    """Load configuration with proper precedence.

    Priority (highest to lowest):
    1. Explicit arguments (from CLI or function call)
    2. config.yaml file (if exists)
    3. Python defaults (EvaluationConfig defaults)

    Args:
        model: Override model from CLI/function
        threshold: Override threshold from CLI/function
        api_base: Override API base from CLI/function
        max_iterations: Override max iterations from CLI/function
        temperature: Override temperature from CLI/function

    Returns:
        EvaluationConfig with all settings applied
    """
    # Start with defaults
    config_values: dict = {}

    # Load from config.yaml if exists
    config_path = find_config_file()
    if config_path:
        try:
            import yaml

            with config_path.open() as f:
                yaml_config = yaml.safe_load(f) or {}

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

                # Extract dimension weights
                if "dimensions" in eval_config:
                    config_values["dimension_weights"] = eval_config["dimensions"]

        except ImportError:
            # yaml not installed, use defaults
            pass
        except (OSError, yaml.YAMLError) as e:
            # Config file error, use defaults
            print(f"Warning: Could not load config file: {e}")

    # Apply CLI/function overrides (highest priority)
    if model is not None:
        config_values["model"] = model
    if threshold is not None:
        config_values["threshold"] = threshold
    if api_base is not None:
        config_values["api_base"] = api_base
    if max_iterations is not None:
        config_values["max_iterations"] = max_iterations
    if temperature is not None:
        config_values["temperature"] = temperature

    # Create config with merged values
    try:
        return EvaluationConfig(**config_values)
    except ValidationError as e:
        raise ValueError(f"Invalid configuration: {e}") from e
