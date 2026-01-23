"""Tests for endurance workout builder."""

import pytest

from opencyclecoach.builders.endurance import build_endurance_workout
from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete, ExperienceLevel
from opencyclecoach.models.workout import StepType


class TestEnduranceWorkoutBuilder:
    """Test suite for endurance workout builder."""

    @pytest.fixture
    def sample_athlete(self):
        """Create a sample athlete."""
        return Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)

    def test_build_endurance_workout_basic(self, sample_athlete):
        """Test basic endurance workout building."""
        workout = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=120, athlete=sample_athlete
        )

        assert workout.name is not None
        assert len(workout.steps) > 0
        assert workout.total_duration_seconds > 0
        assert workout.validate_duration()

    def test_endurance_workout_has_warmup_cooldown(self, sample_athlete):
        """Test that endurance workout has warmup and cooldown."""
        workout = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=120, athlete=sample_athlete
        )

        step_types = [step.step_type for step in workout.steps]
        assert StepType.WARMUP in step_types
        assert StepType.COOLDOWN in step_types

    def test_endurance_workout_has_steady_zone2(self, sample_athlete):
        """Test that endurance workout has steady Zone 2 section."""
        workout = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=120, athlete=sample_athlete
        )

        step_types = [step.step_type for step in workout.steps]
        assert StepType.STEADY in step_types

    def test_endurance_workout_zone2_power(self, sample_athlete):
        """Test that endurance workout targets Zone 2 power."""
        workout = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=120, athlete=sample_athlete
        )

        # Find steady step
        steady_steps = [s for s in workout.steps if s.step_type == StepType.STEADY]
        assert len(steady_steps) > 0

        for step in steady_steps:
            if step.power_target_percent_ftp:
                # Zone 2 is typically 55-75% FTP, we target 65%
                assert 55 <= step.power_target_percent_ftp <= 75

    def test_endurance_workout_duration_adjustment(self, sample_athlete):
        """Test that endurance workout adjusts to target duration."""
        workout_short = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=60, athlete=sample_athlete
        )
        workout_long = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=180, athlete=sample_athlete
        )

        # Longer workout should have more total time
        assert workout_long.total_duration_seconds > workout_short.total_duration_seconds

    def test_endurance_workout_shorter_warmup_cooldown(self, sample_athlete):
        """Test that shorter endurance rides use shorter warmup/cooldown."""
        workout_short = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=60, athlete=sample_athlete
        )
        workout_long = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=180, athlete=sample_athlete
        )

        # Short workout should have shorter warmup
        short_warmup = next(
            s for s in workout_short.steps if s.step_type == StepType.WARMUP
        )
        long_warmup = next(
            s for s in workout_long.steps if s.step_type == StepType.WARMUP
        )

        # Short ride: 5 min warmup, long ride: 10 min warmup
        assert short_warmup.duration_seconds <= long_warmup.duration_seconds

    def test_endurance_workout_power_targets(self, sample_athlete):
        """Test that endurance workout has appropriate power targets."""
        workout = build_endurance_workout(
            SessionIntent.ENDURANCE, duration_minutes=120, athlete=sample_athlete
        )

        # All steps should have power targets
        for step in workout.steps:
            assert (
                step.power_target_watts is not None
                or step.power_target_percent_ftp is not None
            )
