"""Workout builder registry for intent-to-builder mapping."""

from typing import Callable, Dict, Optional

from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete
from opencyclecoach.models.workout import Workout

# Type alias for builder functions
BuilderFunction = Callable[[SessionIntent, int, Athlete, Optional[int]], Workout]


class WorkoutBuilderRegistry:
    """Registry for mapping session intents to workout builders."""

    def __init__(self):
        """Initialize the registry with empty builder map."""
        self._builders: Dict[SessionIntent, BuilderFunction] = {}

    def register(
        self, intent: SessionIntent, builder: BuilderFunction
    ) -> "WorkoutBuilderRegistry":
        """
        Register a builder function for a specific intent.

        Args:
            intent: The session intent this builder handles
            builder: Builder function with signature:
                    (intent, duration_min, athlete, week_index) -> Workout

        Returns:
            Self for method chaining
        """
        self._builders[intent] = builder
        return self

    def build(
        self,
        intent: SessionIntent,
        duration_minutes: int,
        athlete: Athlete,
        week_index: Optional[int] = None,
    ) -> Workout:
        """
        Build a workout for the given intent and parameters.

        Args:
            intent: The session intent/type
            duration_minutes: Target duration in minutes
            athlete: Athlete profile with FTP and other data
            week_index: Optional week index for progression (0-based)

        Returns:
            A Workout object

        Raises:
            ValueError: If no builder is registered for the intent
        """
        if intent not in self._builders:
            raise ValueError(f"No builder registered for intent: {intent}")

        builder = self._builders[intent]
        return builder(intent, duration_minutes, athlete, week_index)

    def has_builder(self, intent: SessionIntent) -> bool:
        """Check if a builder is registered for the given intent."""
        return intent in self._builders

    def get_registered_intents(self) -> list[SessionIntent]:
        """Get list of all registered intents."""
        return list(self._builders.keys())


# Global registry instance
_default_registry: Optional[WorkoutBuilderRegistry] = None


def get_default_registry() -> WorkoutBuilderRegistry:
    """Get or create the default global registry."""
    global _default_registry
    if _default_registry is None:
        _default_registry = WorkoutBuilderRegistry()
    return _default_registry
