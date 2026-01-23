"""Tests for state manager."""

import json
import tempfile
from datetime import date, datetime
from pathlib import Path

import pytest

from opencyclecoach.storage.state_manager import StateManager
from opencyclecoach.models.state import State


class TestStateManager:
    """Test suite for StateManager."""

    def test_state_manager_creation(self):
        """Test state manager creation with custom directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = StateManager(data_dir=tmpdir)
            assert manager.data_dir == Path(tmpdir)
            assert manager.state_file == Path(tmpdir) / "state.json"
            assert manager.data_dir.exists()

    def test_load_default_state(self):
        """Test loading default state when file doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = StateManager(data_dir=tmpdir)
            state = manager.load()

            assert isinstance(state, State)
            assert state.current_block_id is None
            assert state.current_week_index == 0
            assert state.awaiting_ftp_test is False

    def test_save_and_load_state(self):
        """Test saving and loading state."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = StateManager(data_dir=tmpdir)

            # Create and save state
            original_state = State(
                current_block_id="test-block-123",
                current_week_index=2,
                awaiting_ftp_test=True,
                last_ftp_update=datetime(2024, 1, 1, 12, 0, 0),
                current_block_start_date=date(2024, 1, 1),
            )
            manager.save(original_state)

            # Load state
            loaded_state = manager.load()

            assert loaded_state.current_block_id == original_state.current_block_id
            assert loaded_state.current_week_index == original_state.current_week_index
            assert loaded_state.awaiting_ftp_test == original_state.awaiting_ftp_test
            assert loaded_state.last_ftp_update == original_state.last_ftp_update
            assert loaded_state.current_block_start_date == original_state.current_block_start_date

    def test_save_atomic_write(self):
        """Test that save uses atomic write (temp file + rename)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = StateManager(data_dir=tmpdir)

            state = State(current_block_id="test-block")
            manager.save(state)

            # Check that state file exists
            assert manager.state_file.exists()

            # Check that no temp files remain
            temp_files = list(manager.data_dir.glob("*.tmp"))
            assert len(temp_files) == 0

    def test_load_invalid_json(self):
        """Test loading state with invalid JSON raises error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = StateManager(data_dir=tmpdir)

            # Write invalid JSON
            with open(manager.state_file, "w") as f:
                f.write("invalid json {")

            with pytest.raises(ValueError, match="Invalid JSON"):
                manager.load()

    def test_load_invalid_state_data(self):
        """Test loading state with invalid data structure raises error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = StateManager(data_dir=tmpdir)

            # Write valid JSON but invalid state structure (missing required fields with wrong types)
            # Pydantic will use defaults for optional fields, but we can test with invalid types
            with open(manager.state_file, "w") as f:
                json.dump({"current_week_index": "invalid", "awaiting_ftp_test": "not_a_bool"}, f)

            # This should raise a validation error
            with pytest.raises(ValueError, match="Failed to load state"):
                manager.load()

    def test_save_creates_directory(self):
        """Test that save creates directory if it doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "nonexistent" / "data"
            manager = StateManager(data_dir=str(data_dir))

            state = State(current_block_id="test-block")
            manager.save(state)

            assert data_dir.exists()
            assert manager.state_file.exists()

    def test_multiple_save_load_cycles(self):
        """Test multiple save/load cycles maintain state correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = StateManager(data_dir=tmpdir)

            # First save
            state1 = State(
                current_block_id="block1",
                current_week_index=0,
            )
            manager.save(state1)
            loaded1 = manager.load()
            assert loaded1.current_block_id == "block1"

            # Second save
            state2 = State(
                current_block_id="block2",
                current_week_index=1,
            )
            manager.save(state2)
            loaded2 = manager.load()
            assert loaded2.current_block_id == "block2"
            assert loaded2.current_week_index == 1

    def test_save_with_all_fields(self):
        """Test saving state with all fields populated."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = StateManager(data_dir=tmpdir)

            state = State(
                current_block_id="full-block",
                current_week_index=3,
                awaiting_ftp_test=True,
                last_ftp_update=datetime(2024, 1, 15, 14, 30, 0),
                last_plan_generation=datetime(2024, 1, 1, 10, 0, 0),
                current_block_start_date=date(2024, 1, 8),
            )
            manager.save(state)

            loaded = manager.load()
            assert loaded.current_block_id == "full-block"
            assert loaded.current_week_index == 3
            assert loaded.awaiting_ftp_test is True
            assert loaded.last_ftp_update == datetime(2024, 1, 15, 14, 30, 0)
            assert loaded.last_plan_generation == datetime(2024, 1, 1, 10, 0, 0)
            assert loaded.current_block_start_date == date(2024, 1, 8)

    def test_state_file_persistence(self):
        """Test that state file persists across manager instances."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # First manager instance
            manager1 = StateManager(data_dir=tmpdir)
            state1 = State(current_block_id="persistent-block")
            manager1.save(state1)

            # Second manager instance (simulating restart)
            manager2 = StateManager(data_dir=tmpdir)
            state2 = manager2.load()

            assert state2.current_block_id == "persistent-block"
