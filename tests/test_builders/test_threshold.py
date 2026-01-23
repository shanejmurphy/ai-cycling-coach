"""Tests for threshold workout builder."""

import pytest

from opencyclecoach.builders.threshold import build_threshold_workout
from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete, ExperienceLevel
from opencyclecoach.models.workout import StepType


class TestThresholdWorkoutBuilder:
    """Test suite for threshold workout builder."""

    @pytest.fixture
    def sample_athlete(self):
        """Create a sample athlete."""
        return Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)

    def test_build_threshold_workout_basic(self, sample_athlete):
        """Test basic threshold workout building."""
        workout = build_threshold_workout(
            SessionIntent.THRESHOLD, duration_minutes=60, athlete=sample_athlete
        )

        assert workout.name is not None
        assert len(workout.steps) > 0
        assert workout.total_duration_seconds > 0
        assert workout.validate_duration()

    def test_threshold_workout_has_warmup_cooldown(self, sample_athlete):
        """Test that threshold workout has warmup and cooldown."""
        workout = build_threshold_workout(
            SessionIntent.THRESHOLD, duration_minutes=60, athlete=sample_athlete
        )

        step_types = [step.step_type for step in workout.steps]
        assert StepType.WARMUP in step_types
        assert StepType.COOLDOWN in step_types

    def test_threshold_workout_has_intervals(self, sample_athlete):
        """Test that threshold workout has intervals."""
        workout = build_threshold_workout(
            SessionIntent.THRESHOLD, duration_minutes=60, athlete=sample_athlete
        )

        step_types = [step.step_type for step in workout.steps]
        assert StepType.INTERVAL in step_types

    def test_threshold_workout_progression_early_weeks(self, sample_athlete):
        """Test threshold workout progression in early weeks."""
        workout_week0 = build_threshold_workout(
            SessionIntent.THRESHOLD,
            duration_minutes=60,
            athlete=sample_athlete,
            week_index=0,
        )

        # Early weeks should use sweet spot (around 92.5% FTP)
        interval_steps = [
            s for s in workout_week0.steps if s.step_type == StepType.INTERVAL
        ]
        assert len(interval_steps) > 0
        # Check that power is around sweet spot
        for step in interval_steps:
            if step.power_target_percent_ftp:
                assert 90 <= step.power_target_percent_ftp <= 95

    def test_threshold_workout_progression_later_weeks(self, sample_athlete):
        """Test threshold workout progression in later weeks."""
        workout_week4 = build_threshold_workout(
            SessionIntent.THRESHOLD,
            duration_minutes=60,
            athlete=sample_athlete,
            week_index=4,
        )

        # Later weeks should use FTP+ (around 102.5% FTP)
        interval_steps = [
            s for s in workout_week4.steps if s.step_type == StepType.INTERVAL
        ]
        assert len(interval_steps) > 0
        # Check that power is around FTP+
        for step in interval_steps:
            if step.power_target_percent_ftp:
                assert 100 <= step.power_target_percent_ftp <= 105

    def test_threshold_workout_duration_adjustment(self, sample_athlete):
        """Test that threshold workout adjusts to target duration."""
        workout_short = build_threshold_workout(
            SessionIntent.THRESHOLD, duration_minutes=45, athlete=sample_athlete
        )
        workout_long = build_threshold_workout(
            SessionIntent.THRESHOLD, duration_minutes=90, athlete=sample_athlete
        )

        # Longer workout should have more total time
        assert workout_long.total_duration_seconds > workout_short.total_duration_seconds

    def test_threshold_workout_power_targets(self, sample_athlete):
        """Test that threshold workout has appropriate power targets."""
        workout = build_threshold_workout(
            SessionIntent.THRESHOLD, duration_minutes=60, athlete=sample_athlete
        )

        # All steps should have power targets (either watts or percent)
        for step in workout.steps:
            assert (
                step.power_target_watts is not None
                or step.power_target_percent_ftp is not None
            )

    def test_threshold_workout_minimum_duration(self, sample_athlete):
        """Test threshold workout with minimum duration."""
        workout = build_threshold_workout(
            SessionIntent.THRESHOLD, duration_minutes=30, athlete=sample_athlete
        )

        # Should still create a valid workout
        assert workout.total_duration_seconds > 0
        assert workout.validate_duration()
