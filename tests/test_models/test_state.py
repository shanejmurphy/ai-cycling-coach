"""Tests for state model."""

import pytest
from datetime import date, datetime

from opencyclecoach.models.state import State


class TestState:
    """Test suite for State model."""

    def test_state_creation_default(self):
        """Test default state creation."""
        state = State()
        assert state.current_block_id is None
        assert state.current_week_index == 0
        assert state.awaiting_ftp_test is False
        assert state.last_ftp_update is None
        assert state.last_plan_generation is None
        assert state.current_block_start_date is None

    def test_state_creation_with_values(self):
        """Test state creation with values."""
        block_id = "test-block-123"
        start_date = date(2024, 1, 1)
        ftp_update = datetime(2024, 1, 1, 12, 0, 0)
        plan_gen = datetime(2024, 1, 1, 13, 0, 0)

        state = State(
            current_block_id=block_id,
            current_week_index=2,
            awaiting_ftp_test=True,
            last_ftp_update=ftp_update,
            last_plan_generation=plan_gen,
            current_block_start_date=start_date,
        )
        assert state.current_block_id == block_id
        assert state.current_week_index == 2
        assert state.awaiting_ftp_test is True
        assert state.last_ftp_update == ftp_update
        assert state.last_plan_generation == plan_gen
        assert state.current_block_start_date == start_date

    def test_state_validation(self):
        """Test state validation."""
        with pytest.raises(ValueError):
            State(current_week_index=-1)

    def test_state_serialization(self):
        """Test state JSON serialization."""
        state = State(
            current_block_id="test-block",
            current_week_index=1,
            awaiting_ftp_test=False,
        )
        # Test that model can be serialized
        data = state.model_dump(mode="json")
        assert data["current_block_id"] == "test-block"
        assert data["current_week_index"] == 1

        # Test that model can be deserialized
        restored = State.model_validate(data)
        assert restored.current_block_id == state.current_block_id
        assert restored.current_week_index == state.current_week_index
