"""Workout builders for generating specific workout types."""

from opencyclecoach.builders.endurance import build_endurance_workout
from opencyclecoach.builders.ftp_test import build_ftp_test_workout
from opencyclecoach.builders.registry import (
    WorkoutBuilderRegistry,
    get_default_registry,
)
from opencyclecoach.builders.threshold import build_threshold_workout
from opencyclecoach.builders.vo2 import build_vo2_workout
from opencyclecoach.models.plan import SessionIntent

__all__ = [
    "WorkoutBuilderRegistry",
    "get_default_registry",
    "build_threshold_workout",
    "build_vo2_workout",
    "build_endurance_workout",
    "build_ftp_test_workout",
]


# Register all builders in the default registry
_default_registry = get_default_registry()
_default_registry.register(SessionIntent.THRESHOLD, build_threshold_workout)
_default_registry.register(SessionIntent.VO2_MAX, build_vo2_workout)
_default_registry.register(SessionIntent.ENDURANCE, build_endurance_workout)
_default_registry.register(SessionIntent.FTP_TEST, build_ftp_test_workout)
