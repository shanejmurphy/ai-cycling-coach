"""Tests for block planner."""

from datetime import date, timedelta

import pytest

from opencyclecoach.engines.block_planner import BlockPlanner
from opencyclecoach.models.plan import BlockFocus, LoadCategory
from opencyclecoach.models.profile import (
    Athlete,
    Availability,
    ExperienceLevel,
    Goal,
    GoalType,
    Preferences,
    UserProfile,
)


@pytest.fixture
def sample_profile():
    """Create a sample user profile for testing."""
    return UserProfile(
        user_id="test_user",
        athlete=Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE),
        goal=Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12),
        availability=Availability(
            days_per_week=5,
            hours_per_week=10.0,
            available_days=[0, 1, 2, 3, 4],  # Mon-Fri
        ),
        preferences=Preferences(
            max_hard_sessions_per_week=2,
            min_rest_days_between_hard=1,
        ),
    )


class TestBlockPlanner:
    """Test suite for BlockPlanner."""

    def test_plan_block_basic(self, sample_profile):
        """Test basic block planning."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)  # Monday

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BASE,
            start_date=start_date,
            duration_weeks=4,
        )

        assert block.block_id is not None
        assert block.focus == BlockFocus.BASE
        assert block.start_date == start_date
        assert block.duration_weeks == 4
        assert len(block.weeks) == 4
        assert block.progression_type == "linear"
        assert block.is_deload is False

    def test_plan_block_weeks_have_sessions(self, sample_profile):
        """Test that all weeks have planned sessions."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BUILD,
            start_date=start_date,
            duration_weeks=4,
        )

        for week in block.weeks:
            assert len(week.sessions) > 0
            assert week.total_minutes > 0
            assert week.block_id == block.block_id
            assert week.week_index in range(4)

    def test_plan_block_dates_assigned(self, sample_profile):
        """Test that sessions have dates assigned."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)  # Monday

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BASE,
            start_date=start_date,
            duration_weeks=3,
        )

        for week in block.weeks:
            assert week.start_date is not None
            # Week start should be a Monday
            assert week.start_date.weekday() == 0

            for session in week.sessions:
                assert session.date is not None
                # Verify date matches day of week
                assert session.date.weekday() == session.day_of_week

    def test_plan_block_progression(self, sample_profile):
        """Test that block shows progression in volume."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BUILD,
            start_date=start_date,
            duration_weeks=4,
            progression_type="linear",
        )

        # Check that weeks have increasing or stable volume (except deload)
        volumes = [week.total_minutes for week in block.weeks]
        
        # First week should have base volume
        base_volume = volumes[0]
        
        # Middle weeks should show progression (or at least not decrease significantly)
        # Last week might be deload, so check first 3 weeks
        for i in range(1, min(3, len(volumes))):
            # Allow some variance but generally should increase or stay similar
            assert volumes[i] >= base_volume * 0.9  # Allow 10% variance

    def test_plan_block_deload_week(self, sample_profile):
        """Test that deload week is included when requested."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BUILD,
            start_date=start_date,
            duration_weeks=4,
            include_deload=True,
        )

        # Last week should be deload (lower volume)
        last_week = block.weeks[-1]
        second_last_week = block.weeks[-2]

        # Deload week should have lower volume
        assert last_week.total_minutes < second_last_week.total_minutes
        assert last_week.load == LoadCategory.LOW

    def test_plan_block_no_deload(self, sample_profile):
        """Test that deload can be disabled."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BUILD,
            start_date=start_date,
            duration_weeks=4,
            include_deload=False,
        )

        # Last week should not be significantly reduced
        last_week = block.weeks[-1]
        second_last_week = block.weeks[-2]

        # Should not have dramatic reduction
        assert last_week.total_minutes >= second_last_week.total_minutes * 0.8

    def test_plan_block_different_focuses(self, sample_profile):
        """Test planning blocks with different focus types."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        for focus in [BlockFocus.BASE, BlockFocus.BUILD, BlockFocus.PEAK]:
            block = planner.plan_block(
                profile=sample_profile,
                block_focus=focus,
                start_date=start_date,
                duration_weeks=3,
            )

            assert block.focus == focus
            assert len(block.weeks) == 3

    def test_plan_block_recovery_focus(self, sample_profile):
        """Test planning a recovery block."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.RECOVERY,
            start_date=start_date,
            duration_weeks=2,
        )

        assert block.focus == BlockFocus.RECOVERY
        assert block.is_deload is True
        assert len(block.weeks) == 2

        # Recovery weeks should have lower load
        for week in block.weeks:
            assert week.load == LoadCategory.LOW

    def test_plan_block_auto_duration(self, sample_profile):
        """Test that block duration is determined automatically."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        # Base block for beginner should be longer
        beginner_profile = sample_profile.model_copy()
        beginner_profile.athlete.experience_level = ExperienceLevel.BEGINNER

        block = planner.plan_block(
            profile=beginner_profile,
            block_focus=BlockFocus.BASE,
            start_date=start_date,
        )

        # Should determine duration automatically (6 weeks for beginner base)
        assert block.duration_weeks >= 3
        assert block.duration_weeks <= 6

    def test_plan_block_different_progression_types(self, sample_profile):
        """Test different progression types."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        for progression_type in ["linear", "step", "exponential"]:
            block = planner.plan_block(
                profile=sample_profile,
                block_focus=BlockFocus.BUILD,
                start_date=start_date,
                duration_weeks=4,
                progression_type=progression_type,
            )

            assert block.progression_type == progression_type
            assert len(block.weeks) == 4

    def test_plan_block_custom_base_hours(self, sample_profile):
        """Test planning with custom base hours per week."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BASE,
            start_date=start_date,
            duration_weeks=3,
            base_hours_per_week=8.0,  # Custom 8 hours
        )

        # First week should be approximately 8 hours (480 minutes)
        first_week = block.weeks[0]
        assert 400 <= first_week.total_minutes <= 600  # Allow some variance

    def test_plan_block_invalid_duration(self, sample_profile):
        """Test that invalid duration raises error."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)

        with pytest.raises(ValueError, match="Block duration must be between 3 and 6 weeks"):
            planner.plan_block(
                profile=sample_profile,
                block_focus=BlockFocus.BASE,
                start_date=start_date,
                duration_weeks=2,  # Too short
            )

        with pytest.raises(ValueError, match="Block duration must be between 3 and 6 weeks"):
            planner.plan_block(
                profile=sample_profile,
                block_focus=BlockFocus.BASE,
                start_date=start_date,
                duration_weeks=10,  # Too long
            )

    def test_plan_block_week_continuity(self, sample_profile):
        """Test that weeks are consecutive."""
        planner = BlockPlanner()
        start_date = date(2024, 1, 1)  # Monday

        block = planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BASE,
            start_date=start_date,
            duration_weeks=4,
        )

        # Check that weeks start on consecutive Mondays
        for i in range(len(block.weeks) - 1):
            current_week_start = block.weeks[i].start_date
            next_week_start = block.weeks[i + 1].start_date
            expected_next = current_week_start + timedelta(days=7)

            assert next_week_start == expected_next
