"""Tests for workout models."""

import pytest

from opencyclecoach.models.workout import StepType, Workout, WorkoutStep


class TestWorkoutStep:
    """Test suite for WorkoutStep model."""

    def test_workout_step_creation(self):
        """Test basic workout step creation."""
        step = WorkoutStep(
            step_type=StepType.INTERVAL,
            duration_seconds=300,
            power_target_watts=200,
        )
        assert step.step_type == StepType.INTERVAL
        assert step.duration_seconds == 300
        assert step.power_target_watts == 200
        assert step.power_target_percent_ftp is None
        assert step.cadence_target is None
        assert step.description is None

    def test_workout_step_with_percent_ftp(self):
        """Test workout step with FTP percentage."""
        step = WorkoutStep(
            step_type=StepType.INTERVAL,
            duration_seconds=300,
            power_target_percent_ftp=90.0,
            cadence_target=90,
        )
        assert step.power_target_percent_ftp == 90.0
        assert step.cadence_target == 90

    def test_workout_step_get_power_watts(self):
        """Test get_power_watts method."""
        # With watts specified
        step1 = WorkoutStep(
            step_type=StepType.INTERVAL,
            duration_seconds=300,
            power_target_watts=200,
        )
        assert step1.get_power_watts(250) == 200

        # With FTP percentage
        step2 = WorkoutStep(
            step_type=StepType.INTERVAL,
            duration_seconds=300,
            power_target_percent_ftp=90.0,
        )
        assert step2.get_power_watts(250) == 225  # 90% of 250

        # With neither
        step3 = WorkoutStep(
            step_type=StepType.INTERVAL,
            duration_seconds=300,
        )
        assert step3.get_power_watts(250) is None

    def test_workout_step_validation(self):
        """Test workout step validation."""
        with pytest.raises(ValueError):
            WorkoutStep(
                step_type=StepType.INTERVAL,
                duration_seconds=0,
            )

        with pytest.raises(ValueError):
            WorkoutStep(
                step_type=StepType.INTERVAL,
                duration_seconds=300,
                power_target_watts=-10,
            )

        with pytest.raises(ValueError):
            WorkoutStep(
                step_type=StepType.INTERVAL,
                duration_seconds=300,
                power_target_percent_ftp=250.0,  # > 200%
            )


class TestWorkout:
    """Test suite for Workout model."""

    @pytest.fixture
    def sample_steps(self):
        """Create sample workout steps."""
        return [
            WorkoutStep(
                step_type=StepType.WARMUP,
                duration_seconds=600,
                power_target_percent_ftp=55.0,
            ),
            WorkoutStep(
                step_type=StepType.INTERVAL,
                duration_seconds=1200,
                power_target_percent_ftp=90.0,
            ),
            WorkoutStep(
                step_type=StepType.COOLDOWN,
                duration_seconds=300,
                power_target_percent_ftp=55.0,
            ),
        ]

    def test_workout_creation(self, sample_steps):
        """Test basic workout creation."""
        workout = Workout(
            name="Test Workout",
            steps=sample_steps,
            total_duration_seconds=2100,
        )
        assert workout.name == "Test Workout"
        assert len(workout.steps) == 3
        assert workout.total_duration_seconds == 2100
        assert workout.description is None

    def test_workout_with_description(self, sample_steps):
        """Test workout with description."""
        workout = Workout(
            name="Test Workout",
            description="A test workout",
            steps=sample_steps,
            total_duration_seconds=2100,
        )
        assert workout.description == "A test workout"

    def test_workout_validate_duration(self, sample_steps):
        """Test workout duration validation."""
        # Valid workout
        workout = Workout(
            name="Test Workout",
            steps=sample_steps,
            total_duration_seconds=2100,  # Matches sum of steps
        )
        assert workout.validate_duration() is True

        # Invalid workout (mismatched duration)
        workout_invalid = Workout(
            name="Test Workout",
            steps=sample_steps,
            total_duration_seconds=3000,  # Doesn't match
        )
        assert workout_invalid.validate_duration() is False

    def test_workout_validation(self):
        """Test workout validation."""
        # Empty steps
        with pytest.raises(ValueError):
            Workout(
                name="Test Workout",
                steps=[],
                total_duration_seconds=0,
            )

        # Invalid duration
        with pytest.raises(ValueError):
            Workout(
                name="Test Workout",
                steps=[
                    WorkoutStep(
                        step_type=StepType.WARMUP,
                        duration_seconds=600,
                    )
                ],
                total_duration_seconds=0,
            )

    def test_workout_serialization(self, sample_steps):
        """Test workout JSON serialization."""
        workout = Workout(
            name="Test Workout",
            description="A test workout",
            steps=sample_steps,
            total_duration_seconds=2100,
        )
        # Test that model can be serialized
        data = workout.model_dump(mode="json")
        assert data["name"] == "Test Workout"
        assert len(data["steps"]) == 3

        # Test that model can be deserialized
        restored = Workout.model_validate(data)
        assert restored.name == workout.name
        assert len(restored.steps) == len(workout.steps)
