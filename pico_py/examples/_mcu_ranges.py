"""Load MCU range overrides for the serial examples."""

from pathlib import Path

from pico_py.mcu import McuRanges


def load_ranges(path: Path) -> McuRanges:
    try:
        import yaml
    except ImportError as error:
        raise ValueError("--ranges-file requires PyYAML (python3 -m pip install PyYAML)") from error

    try:
        with path.open(encoding="utf-8") as stream:
            config = yaml.safe_load(stream)
    except yaml.YAMLError as error:
        raise ValueError(f"invalid YAML in {path}: {error}") from error

    if not isinstance(config, dict) or "mcu_ranges" not in config:
        raise ValueError(f"{path} must contain an mcu_ranges mapping")
    return McuRanges.from_mapping(config["mcu_ranges"])
