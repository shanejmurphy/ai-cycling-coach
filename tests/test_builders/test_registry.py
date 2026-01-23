"""Tests for workout builder registry."""

import pytest

from opencyclecoach.builders.registry import WorkoutBuilderRegistry, get_default_registry
from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete, ExperienceLevel
from opencyclecoach.models.workout import Workout


def _get_enum_value(enum_or_str):
    """Get the value from an enum or return the string if it's already a string."""
    # String enums (str, Enum) are instances of str, so check for enum type first
    from enum import Enum
    if isinstance(enum_or_str, Enum):
        return enum_or_str.value
    if isinstance(enum_or_str, str):
        return enum_or_str
    return str(enum_or_str)


class TestWorkoutBuilderRegistry:
    """Test suite for WorkoutBuilderRegistry."""

    def test_registry_creation(self):
        """Test registry creation."""
        registry = WorkoutBuilderRegistry()
        assert len(registry.get_registered_intents()) == 0

    def test_register_builder(self):
        """Test registering a builder."""
        registry = WorkoutBuilderRegistry()

        def dummy_builder(intent, duration_min, athlete, week_index):
            return Workout(
                name="Dummy",
                steps=[],
                total_duration_seconds=60,
            )

        registry.register(SessionIntent.THRESHOLD, dummy_builder)
        assert registry.has_builder(SessionIntent.THRESHOLD)
        assert SessionIntent.THRESHOLD in registry.get_registered_intents()

    def test_register_method_chaining(self):
        """Test that register returns self for chaining."""
        registry = WorkoutBuilderRegistry()

        def dummy_builder(intent, duration_min, athlete, week_index):
            return Workout(
                name="Dummy",
                steps=[],
                total_duration_seconds=60,
            )

        result = registry.register(SessionIntent.THRESHOLD, dummy_builder)
        assert result is registry

    def test_build_workout(self):
        """Test building a workout."""
        registry = WorkoutBuilderRegistry()
        athlete = Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)

        def test_builder(intent, duration_min, athlete, week_index):
            # Create a minimal workout with at least one step
            from opencyclecoach.models.workout import StepType, WorkoutStep
            intent_val = _get_enum_value(intent)
            return Workout(
                name=f"Test {intent_val}",
                steps=[
                    WorkoutStep(
                        step_type=StepType.STEADY,
                        duration_seconds=duration_min * 60,
                        power_target_percent_ftp=50.0,
                    )
                ],
                total_duration_seconds=duration_min * 60,
            )

        registry.register(SessionIntent.THRESHOLD, test_builder)
        workout = registry.build(
            SessionIntent.THRESHOLD, duration_minutes=60, athlete=athlete
        )
        assert workout.name == "Test threshold"
        assert workout.total_duration_seconds == 3600

    def test_build_workout_with_week_index(self):
        """Test building a workout with week index."""
        registry = WorkoutBuilderRegistry()
        athlete = Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)

        def test_builder(intent, duration_min, athlete, week_index):
            from opencyclecoach.models.workout import StepType, WorkoutStep
            week_name = f"Week {week_index}" if week_index is not None else "No week"
            return Workout(
                name=week_name,
                steps=[
                    WorkoutStep(
                        step_type=StepType.STEADY,
                        duration_seconds=duration_min * 60,
                        power_target_percent_ftp=50.0,
                    )
                ],
                total_duration_seconds=duration_min * 60,
            )

        registry.register(SessionIntent.THRESHOLD, test_builder)
        workout = registry.build(
            SessionIntent.THRESHOLD, duration_minutes=60, athlete=athlete, week_index=3
        )
        assert workout.name == "Week 3"

    def test_build_unregistered_intent(self):
        """Test that building unregistered intent raises error."""
        registry = WorkoutBuilderRegistry()
        athlete = Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)

        with pytest.raises(ValueError, match="No builder registered"):
            registry.build(SessionIntent.THRESHOLD, duration_minutes=60, athlete=athlete)

    def test_has_builder(self):
        """Test has_builder method."""
        registry = WorkoutBuilderRegistry()

        def dummy_builder(intent, duration_min, athlete, week_index):
            return Workout(
                name="Dummy",
                steps=[],
                total_duration_seconds=60,
            )

        assert registry.has_builder(SessionIntent.THRESHOLD) is False
        registry.register(SessionIntent.THRESHOLD, dummy_builder)
        assert registry.has_builder(SessionIntent.THRESHOLD) is True
        assert registry.has_builder(SessionIntent.VO2_MAX) is False

    def test_get_registered_intents(self):
        """Test get_registered_intents method."""
        registry = WorkoutBuilderRegistry()

        def dummy_builder(intent, duration_min, athlete, week_index):
            return Workout(
                name="Dummy",
                steps=[],
                total_duration_seconds=60,
            )

        assert len(registry.get_registered_intents()) == 0

        registry.register(SessionIntent.THRESHOLD, dummy_builder)
        registry.register(SessionIntent.VO2_MAX, dummy_builder)

        intents = registry.get_registered_intents()
        assert len(intents) == 2
        assert SessionIntent.THRESHOLD in intents
        assert SessionIntent.VO2_MAX in intents


class TestDefaultRegistry:
    """Test suite for default registry."""

    def test_get_default_registry(self):
        """Test getting default registry."""
        registry1 = get_default_registry()
        registry2 = get_default_registry()
        # Should return the same instance
        assert registry1 is registry2

    def test_default_registry_has_builders(self):
        """Test that default registry has builders registered."""
        # Import to trigger registration
        from opencyclecoach.builders import get_default_registry

        registry = get_default_registry()
        # Should have at least some builders registered
        assert registry.has_builder(SessionIntent.THRESHOLD)
        assert registry.has_builder(SessionIntent.VO2_MAX)
        assert registry.has_builder(SessionIntent.ENDURANCE)
        assert registry.has_builder(SessionIntent.FTP_TEST)
