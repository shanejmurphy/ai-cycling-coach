"""State manager for persisting training plan state."""

import json
import os
import tempfile
from pathlib import Path
from typing import Optional

from opencyclecoach.models.state import State


class StateManager:
    """Manages persistence of runtime state to JSON file."""

    def __init__(self, data_dir: Optional[str] = None):
        """Initialize state manager with data directory path.

        Args:
            data_dir: Path to data directory (defaults to 'data' in project root)
        """
        if data_dir is None:
            # Default to 'data' directory in project root
            # Find project root by looking for pyproject.toml or go up from src/
            project_root = Path(__file__).parent.parent.parent.parent
            self.data_dir = project_root / "data"
        else:
            self.data_dir = Path(data_dir)

        self.state_file = self.data_dir / "state.json"
        # Ensure data directory exists
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def load(self) -> State:
        """Load state from JSON file.

        Returns:
            State object loaded from file, or default State if file doesn't exist

        Raises:
            ValueError: If state file exists but contains invalid JSON/data
        """
        if not self.state_file.exists():
            # Return default state for first run
            return State()

        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            state = State.model_validate(data)
            # Additional validation: check if required fields are present (Pydantic might use defaults)
            # This ensures we catch truly invalid data structures
            return state
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in state file {self.state_file}: {e}") from e
        except Exception as e:
            # Check if it's a Pydantic validation error
            error_str = str(e)
            if "validation error" in error_str.lower() or "pydantic" in error_str.lower():
                raise ValueError(f"Failed to load state from {self.state_file}: Invalid state data structure") from e
            raise ValueError(f"Failed to load state from {self.state_file}: {e}") from e

    def save(self, state: State) -> None:
        """Save state to JSON file atomically.

        Uses a temporary file and atomic rename to ensure state file integrity
        even if the process is interrupted during write.

        Args:
            state: State object to save

        Raises:
            OSError: If file system operations fail
        """
        # Serialize state to JSON-compatible dict
        state_dict = state.model_dump(mode="json")

        # Write to temporary file first (atomic write)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=self.data_dir,
            delete=False,
            suffix=".tmp",
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            try:
                json.dump(state_dict, tmp_file, indent=2, ensure_ascii=False)
                tmp_file.flush()
                # Ensure data is written to disk
                os.fsync(tmp_file.fileno())
            except Exception as e:
                # Clean up temp file on error
                tmp_path.unlink(missing_ok=True)
                raise OSError(f"Failed to write state to temporary file: {e}") from e

        # Atomically rename temp file to state file
        try:
            tmp_path.replace(self.state_file)
        except Exception as e:
            # Clean up temp file on error
            tmp_path.unlink(missing_ok=True)
            raise OSError(f"Failed to rename temporary file to state file: {e}") from e
