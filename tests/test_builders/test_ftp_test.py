"""Tests for FTP test workout builder."""

import pytest

from opencyclecoach.builders.ftp_test import build_ftp_test_workout
from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete, ExperienceLevel
from opencyclecoach.models.workout import StepType


class TestFTPTestWorkoutBuilder:
    """Test suite for FTP test workout builder."""

    @pytest.fixture
    def sample_athlete(self):
        """Create a sample athlete."""
        return Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)

    def test_build_ftp_test_workout_basic(self, sample_athlete):
        """Test basic FTP test workout building."""
        workout = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=30, athlete=sample_athlete
        )

        assert workout.name is not None
        assert "Ramp" in workout.name or "FTP" in workout.name
        assert len(workout.steps) > 0
        assert workout.total_duration_seconds > 0
        assert workout.validate_duration()

    def test_ftp_test_workout_has_warmup_cooldown(self, sample_athlete):
        """Test that FTP test workout has warmup and cooldown."""
        workout = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=30, athlete=sample_athlete
        )

        step_types = [step.step_type for step in workout.steps]
        assert StepType.WARMUP in step_types
        assert StepType.COOLDOWN in step_types

    def test_ftp_test_workout_has_ramp(self, sample_athlete):
        """Test that FTP test workout has ramp intervals."""
        workout = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=30, athlete=sample_athlete
        )

        # Should have multiple interval steps (ramp)
        interval_steps = [
            s for s in workout.steps if s.step_type == StepType.INTERVAL
        ]
        assert len(interval_steps) > 0

    def test_ftp_test_workout_ramp_progression(self, sample_athlete):
        """Test that FTP test workout has progressive ramp."""
        workout = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=30, athlete=sample_athlete
        )

        # Find interval steps (ramp)
        interval_steps = [
            s for s in workout.steps if s.step_type == StepType.INTERVAL
        ]
        assert len(interval_steps) >= 10  # Should have at least 10 minutes of ramp

        # Check that power increases (starts at 50% FTP, increases by 5% per minute)
        powers = [
            s.power_target_percent_ftp
            for s in interval_steps
            if s.power_target_percent_ftp is not None
        ]
        if len(powers) > 1:
            # First should be around 50%
            assert 45 <= powers[0] <= 55
            # Last should be higher
            assert powers[-1] > powers[0]

    def test_ftp_test_workout_one_minute_steps(self, sample_athlete):
        """Test that FTP test ramp has 1-minute steps."""
        workout = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=30, athlete=sample_athlete
        )

        # Interval steps should be 1 minute each
        interval_steps = [
            s for s in workout.steps if s.step_type == StepType.INTERVAL
        ]
        for step in interval_steps:
            assert step.duration_seconds == 60

    def test_ftp_test_workout_description(self, sample_athlete):
        """Test that FTP test workout has helpful description."""
        workout = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=30, athlete=sample_athlete
        )

        assert workout.description is not None
        assert "ramp" in workout.description.lower() or "test" in workout.description.lower()

    def test_ftp_test_workout_duration_adjustment(self, sample_athlete):
        """Test that FTP test workout adjusts to target duration when possible."""
        # FTP test has minimum structure: 10 min warmup + 10 min ramp + 10 min cooldown = 30 min
        # So 20 min request will result in 30 min (minimum)
        workout_short = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=20, athlete=sample_athlete
        )
        workout_long = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=40, athlete=sample_athlete
        )

        # Longer workout should have more ramp time (if duration allows)
        # 20 min -> 30 min (minimum), 40 min -> 40 min (10+20+10)
        assert workout_long.total_duration_seconds >= workout_short.total_duration_seconds
        # Verify that 40 min workout has longer ramp than 20 min workout
        assert workout_long.total_duration_seconds > workout_short.total_duration_seconds

    def test_ftp_test_workout_power_targets(self, sample_athlete):
        """Test that FTP test workout has appropriate power targets."""
        workout = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=30, athlete=sample_athlete
        )

        # All steps should have power targets
        for step in workout.steps:
            assert (
                step.power_target_watts is not None
                or step.power_target_percent_ftp is not None
            )

    def test_ftp_test_workout_minimum_ramp(self, sample_athlete):
        """Test that FTP test workout has minimum ramp duration."""
        workout = build_ftp_test_workout(
            SessionIntent.FTP_TEST, duration_minutes=25, athlete=sample_athlete
        )

        # Should have at least 10 minutes of ramp
        interval_steps = [
            s for s in workout.steps if s.step_type == StepType.INTERVAL
        ]
        total_ramp_seconds = sum(s.duration_seconds for s in interval_steps)
        assert total_ramp_seconds >= 600  # 10 minutes minimum
