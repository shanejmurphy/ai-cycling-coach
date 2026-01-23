"""Tests for strategy engine."""

import pytest
from datetime import date

from opencyclecoach.engines.strategy import StrategyEngine, StrategyConfig
from opencyclecoach.models.plan import BlockFocus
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
    """Create a sample user profile."""
    return UserProfile(
        user_id="test_user",
        athlete=Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE),
        goal=Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12),
        availability=Availability(
            days_per_week=5,
            hours_per_week=10.0,
            available_days=[0, 1, 2, 3, 4],
        ),
    )


class TestStrategyEngine:
    """Test suite for StrategyEngine."""

    def test_generate_strategy_basic(self, sample_profile):
        """Test basic strategy generation."""
        engine = StrategyEngine()
        strategy = engine.generate_strategy(sample_profile)

        assert isinstance(strategy, StrategyConfig)
        assert strategy.block_focus in BlockFocus
        assert strategy.progression_type in ["linear", "step", "exponential"]
        assert strategy.duration_weeks is not None
        assert strategy.base_hours_per_week == 10.0
        assert strategy.include_deload is True

    def test_select_focus_ftp_improvement(self):
        """Test focus selection for FTP improvement goal."""
        engine = StrategyEngine()

        # Early in plan (0% progress)
        focus = engine.select_focus(
            GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12, current_week=0
        )
        assert focus == BlockFocus.BASE

        # Middle of plan (50% progress)
        focus = engine.select_focus(
            GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12, current_week=6
        )
        assert focus == BlockFocus.BUILD

        # Late in plan (80% progress)
        focus = engine.select_focus(
            GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12, current_week=10
        )
        assert focus == BlockFocus.PEAK

    def test_select_focus_endurance(self):
        """Test focus selection for endurance goal."""
        engine = StrategyEngine()

        # Early in plan
        focus = engine.select_focus(
            GoalType.ENDURANCE, time_horizon_weeks=16, current_week=0
        )
        assert focus == BlockFocus.BASE

        # Late in plan
        focus = engine.select_focus(
            GoalType.ENDURANCE, time_horizon_weeks=16, current_week=12
        )
        assert focus == BlockFocus.BUILD

    def test_select_focus_racing(self):
        """Test focus selection for racing goal."""
        engine = StrategyEngine()

        # Early in plan
        focus = engine.select_focus(
            GoalType.RACING, time_horizon_weeks=12, current_week=0
        )
        assert focus == BlockFocus.BUILD

        # Late in plan
        focus = engine.select_focus(
            GoalType.RACING, time_horizon_weeks=12, current_week=7
        )
        assert focus == BlockFocus.PEAK

    def test_select_focus_event_preparation(self):
        """Test focus selection for event preparation."""
        engine = StrategyEngine()

        # Early in plan
        focus = engine.select_focus(
            GoalType.EVENT_PREPARATION, time_horizon_weeks=20, current_week=0
        )
        assert focus == BlockFocus.BASE

        # Middle of plan
        focus = engine.select_focus(
            GoalType.EVENT_PREPARATION, time_horizon_weeks=20, current_week=10
        )
        assert focus == BlockFocus.BUILD

        # Late in plan
        focus = engine.select_focus(
            GoalType.EVENT_PREPARATION, time_horizon_weeks=20, current_week=15
        )
        assert focus == BlockFocus.PEAK

    def test_determine_progression_beginner(self):
        """Test progression determination for beginners."""
        engine = StrategyEngine()

        # Beginners should use linear progression
        progression = engine.determine_progression(
            ExperienceLevel.BEGINNER, BlockFocus.BASE
        )
        assert progression == "linear"

        progression = engine.determine_progression(
            ExperienceLevel.BEGINNER, BlockFocus.BUILD
        )
        assert progression == "linear"

    def test_determine_progression_intermediate(self):
        """Test progression determination for intermediate."""
        engine = StrategyEngine()

        # Intermediate: linear for base, step for build/peak
        progression = engine.determine_progression(
            ExperienceLevel.INTERMEDIATE, BlockFocus.BASE
        )
        assert progression == "linear"

        progression = engine.determine_progression(
            ExperienceLevel.INTERMEDIATE, BlockFocus.BUILD
        )
        assert progression == "step"

    def test_determine_progression_advanced(self):
        """Test progression determination for advanced."""
        engine = StrategyEngine()

        # Advanced: exponential for peak, step for build, linear for base
        progression = engine.determine_progression(
            ExperienceLevel.ADVANCED, BlockFocus.PEAK
        )
        assert progression == "exponential"

        progression = engine.determine_progression(
            ExperienceLevel.ADVANCED, BlockFocus.BUILD
        )
        assert progression == "step"

        progression = engine.determine_progression(
            ExperienceLevel.ADVANCED, BlockFocus.BASE
        )
        assert progression == "linear"

    def test_calculate_load_ramp_rate_beginner(self):
        """Test load ramp rate calculation for beginners."""
        engine = StrategyEngine()

        # Beginners should have conservative ramp rate
        rate = engine.calculate_load_ramp_rate(
            ExperienceLevel.BEGINNER, BlockFocus.BASE
        )
        assert 0 < rate < 0.05  # Should be around 3%

    def test_calculate_load_ramp_rate_advanced(self):
        """Test load ramp rate calculation for advanced."""
        engine = StrategyEngine()

        # Advanced should have higher ramp rate
        rate = engine.calculate_load_ramp_rate(
            ExperienceLevel.ADVANCED, BlockFocus.BUILD
        )
        assert rate > 0.05  # Should be higher than beginner

    def test_calculate_load_ramp_rate_recovery(self):
        """Test load ramp rate for recovery blocks."""
        engine = StrategyEngine()

        # Recovery should have negative ramp (decrease)
        rate = engine.calculate_load_ramp_rate(
            ExperienceLevel.INTERMEDIATE, BlockFocus.RECOVERY
        )
        assert rate < 0

    def test_generate_strategy_with_progress(self, sample_profile):
        """Test strategy generation with plan progress."""
        engine = StrategyEngine()

        # Early in plan
        strategy_early = engine.generate_strategy(
            sample_profile, current_week_in_plan=0
        )
        assert strategy_early.block_focus == BlockFocus.BASE

        # Later in plan
        strategy_late = engine.generate_strategy(
            sample_profile, current_week_in_plan=10
        )
        assert strategy_late.block_focus in [BlockFocus.BUILD, BlockFocus.PEAK]

    def test_generate_strategy_different_experience_levels(self):
        """Test strategy generation for different experience levels."""
        engine = StrategyEngine()

        for exp_level in ExperienceLevel:
            profile = UserProfile(
                user_id="test",
                athlete=Athlete(ftp=250, experience_level=exp_level),
                goal=Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12),
                availability=Availability(
                    days_per_week=5,
                    hours_per_week=10.0,
                    available_days=[0, 1, 2, 3, 4],
                ),
            )

            strategy = engine.generate_strategy(profile)
            assert strategy.block_focus in BlockFocus
            assert strategy.progression_type in ["linear", "step", "exponential"]

    def test_generate_strategy_deload_inclusion(self, sample_profile):
        """Test that deload is included for longer blocks."""
        engine = StrategyEngine()

        strategy = engine.generate_strategy(sample_profile)
        # Blocks >= 3 weeks should include deload
        if strategy.duration_weeks >= 3:
            assert strategy.include_deload is True
