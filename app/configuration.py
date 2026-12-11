"""Read private JSON settings and replace them without truncating existing files."""

import json
from pathlib import Path
import tempfile


class ConfigurationError(Exception):
    """An error safe to display without file contents or credentials."""


def read_settings(path):
    try:
        values = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise ConfigurationError("Cannot read configuration. Check the file exists and contains valid UTF-8 JSON.") from None
    if not isinstance(values, dict):
        raise ConfigurationError("Configuration must be a JSON object.")
    return values


def save_settings(path, values):
    path = Path(path)
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".config-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(values, stream, indent=2)
        temporary.replace(path)
    except OSError:
        raise ConfigurationError("Cannot save configuration. Check folder permissions and free disk space; the previous file was preserved.") from None
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                raise ConfigurationError("Cannot remove a temporary settings file. Check permissions in the private configuration folder.") from None
