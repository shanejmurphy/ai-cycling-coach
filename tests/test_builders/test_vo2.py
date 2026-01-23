"""Tests for VO2 max workout builder."""

import pytest

from opencyclecoach.builders.vo2 import build_vo2_workout
from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete, ExperienceLevel
from opencyclecoach.models.workout import StepType


class TestVO2WorkoutBuilder:
    """Test suite for VO2 max workout builder."""

    @pytest.fixture
    def sample_athlete(self):
        """Create a sample athlete."""
        return Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)

    def test_build_vo2_workout_basic(self, sample_athlete):
        """Test basic VO2 workout building."""
        workout = build_vo2_workout(
            SessionIntent.VO2_MAX, duration_minutes=60, athlete=sample_athlete
        )

        assert workout.name is not None
        assert len(workout.steps) > 0
        assert workout.total_duration_seconds > 0
        assert workout.validate_duration()

    def test_vo2_workout_has_warmup_cooldown(self, sample_athlete):
        """Test that VO2 workout has warmup and cooldown."""
        workout = build_vo2_workout(
            SessionIntent.VO2_MAX, duration_minutes=60, athlete=sample_athlete
        )

        step_types = [step.step_type for step in workout.steps]
        assert StepType.WARMUP in step_types
        assert StepType.COOLDOWN in step_types

    def test_vo2_workout_has_intervals(self, sample_athlete):
        """Test that VO2 workout has intervals."""
        workout = build_vo2_workout(
            SessionIntent.VO2_MAX, duration_minutes=60, athlete=sample_athlete
        )

        step_types = [step.step_type for step in workout.steps]
        assert StepType.INTERVAL in step_types

    def test_vo2_workout_progression_early_weeks(self, sample_athlete):
        """Test VO2 workout progression in early weeks."""
        workout_week0 = build_vo2_workout(
            SessionIntent.VO2_MAX,
            duration_minutes=60,
            athlete=sample_athlete,
            week_index=0,
        )

        # Early weeks should use lower intensity (around 112.5% FTP)
        interval_steps = [
            s for s in workout_week0.steps if s.step_type == StepType.INTERVAL
        ]
        assert len(interval_steps) > 0
        for step in interval_steps:
            if step.power_target_percent_ftp:
                assert 110 <= step.power_target_percent_ftp <= 115

    def test_vo2_workout_progression_later_weeks(self, sample_athlete):
        """Test VO2 workout progression in later weeks."""
        workout_week4 = build_vo2_workout(
            SessionIntent.VO2_MAX,
            duration_minutes=60,
            athlete=sample_athlete,
            week_index=4,
        )

        # Later weeks should use higher intensity (around 122.5% FTP)
        interval_steps = [
            s for s in workout_week4.steps if s.step_type == StepType.INTERVAL
        ]
        assert len(interval_steps) > 0
        for step in interval_steps:
            if step.power_target_percent_ftp:
                assert 120 <= step.power_target_percent_ftp <= 125

    def test_vo2_workout_has_recovery_between_intervals(self, sample_athlete):
        """Test that VO2 workout has recovery between intervals."""
        workout = build_vo2_workout(
            SessionIntent.VO2_MAX, duration_minutes=60, athlete=sample_athlete
        )

        step_types = [step.step_type for step in workout.steps]
        assert StepType.RECOVERY in step_types

    def test_vo2_workout_duration_adjustment(self, sample_athlete):
        """Test that VO2 workout adjusts to target duration."""
        workout_short = build_vo2_workout(
            SessionIntent.VO2_MAX, duration_minutes=45, athlete=sample_athlete
        )
        workout_long = build_vo2_workout(
            SessionIntent.VO2_MAX, duration_minutes=75, athlete=sample_athlete
        )

        # Longer workout should have more total time
        assert workout_long.total_duration_seconds > workout_short.total_duration_seconds

    def test_vo2_workout_power_targets(self, sample_athlete):
        """Test that VO2 workout has appropriate power targets."""
        workout = build_vo2_workout(
            SessionIntent.VO2_MAX, duration_minutes=60, athlete=sample_athlete
        )

        # All steps should have power targets
        for step in workout.steps:
            assert (
                step.power_target_watts is not None
                or step.power_target_percent_ftp is not None
            )

    def test_vo2_workout_minimum_intervals(self, sample_athlete):
        """Test that VO2 workout has minimum number of intervals."""
        workout = build_vo2_workout(
            SessionIntent.VO2_MAX, duration_minutes=40, athlete=sample_athlete
        )

        interval_steps = [
            s for s in workout.steps if s.step_type == StepType.INTERVAL
        ]
        # Should have at least 3 intervals
        assert len(interval_steps) >= 3
