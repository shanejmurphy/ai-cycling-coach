"""Tests for plan models."""

import pytest
from datetime import date

from opencyclecoach.models.plan import (
    BlockFocus,
    LoadCategory,
    PlannedSession,
    SessionIntent,
    TrainingBlock,
    TrainingWeek,
)


class TestPlannedSession:
    """Test suite for PlannedSession model."""

    def test_planned_session_creation(self):
        """Test basic planned session creation."""
        session = PlannedSession(
            day_of_week=0,
            intent=SessionIntent.THRESHOLD,
            duration_minutes=60,
            load=LoadCategory.HIGH,
        )
        assert session.day_of_week == 0
        assert session.intent == SessionIntent.THRESHOLD
        assert session.duration_minutes == 60
        assert session.load == LoadCategory.HIGH
        assert session.date is None
        assert session.workout_id is None

    def test_planned_session_with_date(self):
        """Test planned session with date."""
        session_date = date(2024, 1, 15)
        session = PlannedSession(
            day_of_week=0,
            intent=SessionIntent.ENDURANCE,
            duration_minutes=120,
            load=LoadCategory.LOW,
            date=session_date,
        )
        assert session.date == session_date

    def test_planned_session_validation(self):
        """Test planned session validation."""
        with pytest.raises(ValueError):
            PlannedSession(
                day_of_week=-1,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            )

        with pytest.raises(ValueError):
            PlannedSession(
                day_of_week=7,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            )

        with pytest.raises(ValueError):
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=0,
                load=LoadCategory.HIGH,
            )


class TestTrainingWeek:
    """Test suite for TrainingWeek model."""

    @pytest.fixture
    def sample_sessions(self):
        """Create sample sessions."""
        return [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=2,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=120,
                load=LoadCategory.LOW,
            ),
        ]

    def test_training_week_creation(self, sample_sessions):
        """Test basic training week creation."""
        week = TrainingWeek(
            week_index=0,
            block_id="test-block",
            sessions=sample_sessions,
            total_minutes=180,
            load=LoadCategory.MODERATE,
        )
        assert week.week_index == 0
        assert week.block_id == "test-block"
        assert len(week.sessions) == 2
        assert week.total_minutes == 180
        assert week.load == LoadCategory.MODERATE
        assert week.start_date is None

    def test_training_week_with_date(self, sample_sessions):
        """Test training week with start date."""
        start_date = date(2024, 1, 1)
        week = TrainingWeek(
            week_index=0,
            block_id="test-block",
            start_date=start_date,
            sessions=sample_sessions,
            total_minutes=180,
            load=LoadCategory.MODERATE,
        )
        assert week.start_date == start_date

    def test_training_week_empty_sessions(self):
        """Test training week with no sessions."""
        week = TrainingWeek(
            week_index=0,
            block_id="test-block",
            sessions=[],
            total_minutes=0,
            load=LoadCategory.LOW,
        )
        assert len(week.sessions) == 0
        assert week.total_minutes == 0

    def test_training_week_validation(self, sample_sessions):
        """Test training week validation."""
        with pytest.raises(ValueError):
            TrainingWeek(
                week_index=-1,
                block_id="test-block",
                sessions=sample_sessions,
                total_minutes=180,
                load=LoadCategory.MODERATE,
            )

        with pytest.raises(ValueError):
            TrainingWeek(
                week_index=0,
                block_id="test-block",
                sessions=sample_sessions,
                total_minutes=-10,
                load=LoadCategory.MODERATE,
            )


class TestTrainingBlock:
    """Test suite for TrainingBlock model."""

    @pytest.fixture
    def sample_weeks(self):
        """Create sample weeks."""
        return [
            TrainingWeek(
                week_index=0,
                block_id="test-block",
                sessions=[],
                total_minutes=300,
                load=LoadCategory.MODERATE,
            ),
            TrainingWeek(
                week_index=1,
                block_id="test-block",
                sessions=[],
                total_minutes=320,
                load=LoadCategory.MODERATE,
            ),
        ]

    def test_training_block_creation(self, sample_weeks):
        """Test basic training block creation."""
        block = TrainingBlock(
            block_id="test-block",
            focus=BlockFocus.BASE,
            duration_weeks=2,
            weeks=sample_weeks,
        )
        assert block.block_id == "test-block"
        assert block.focus == BlockFocus.BASE
        assert block.duration_weeks == 2
        assert len(block.weeks) == 2
        assert block.start_date is None
        assert block.progression_type == "linear"
        assert block.is_deload is False

    def test_training_block_with_start_date(self, sample_weeks):
        """Test training block with start date."""
        start_date = date(2024, 1, 1)
        block = TrainingBlock(
            block_id="test-block",
            focus=BlockFocus.BUILD,
            start_date=start_date,
            duration_weeks=2,
            weeks=sample_weeks,
        )
        assert block.start_date == start_date

    def test_training_block_deload(self, sample_weeks):
        """Test training block marked as deload."""
        block = TrainingBlock(
            block_id="recovery-block",
            focus=BlockFocus.RECOVERY,
            duration_weeks=2,
            weeks=sample_weeks,
            is_deload=True,
        )
        assert block.is_deload is True
        assert block.focus == BlockFocus.RECOVERY

    def test_training_block_custom_progression(self, sample_weeks):
        """Test training block with custom progression."""
        block = TrainingBlock(
            block_id="test-block",
            focus=BlockFocus.BUILD,
            duration_weeks=2,
            weeks=sample_weeks,
            progression_type="exponential",
        )
        assert block.progression_type == "exponential"

    def test_training_block_validation(self, sample_weeks):
        """Test training block validation."""
        with pytest.raises(ValueError):
            TrainingBlock(
                block_id="test-block",
                focus=BlockFocus.BASE,
                duration_weeks=0,
                weeks=sample_weeks,
            )

        with pytest.raises(ValueError):
            TrainingBlock(
                block_id="test-block",
                focus=BlockFocus.BASE,
                duration_weeks=13,
                weeks=sample_weeks,
            )

    def test_training_block_empty_weeks(self):
        """Test training block with no weeks."""
        block = TrainingBlock(
            block_id="test-block",
            focus=BlockFocus.BASE,
            duration_weeks=4,
            weeks=[],
        )
        assert len(block.weeks) == 0
