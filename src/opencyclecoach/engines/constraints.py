"""Constraint engine for validating training plan rules."""

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from opencyclecoach.models.plan import LoadCategory, PlannedSession, SessionIntent, TrainingWeek
from opencyclecoach.models.profile import Preferences, UserProfile


def _get_enum_value(enum_or_str):
    """Get the value from an enum or return the string if it's already a string."""
    if isinstance(enum_or_str, str):
        return enum_or_str
    return enum_or_str.value


class ConstraintViolation(BaseModel):
    """Represents a constraint violation with a clear message."""

    rule_name: str = Field(..., description="Name of the violated rule")
    message: str = Field(..., description="Human-readable violation message")
    severity: str = Field(
        default="error", description="Severity level: 'error' or 'warning'"
    )
    affected_sessions: List[int] = Field(
        default_factory=list, description="Indices of sessions that violate the rule"
    )

    model_config = ConfigDict(use_enum_values=True)


class ConstraintEngine:
    """Engine for validating training plan constraints and rules."""

    def __init__(self, preferences: Optional[Preferences] = None):
        """
        Initialize the constraint engine.

        Args:
            preferences: User preferences for constraint rules. If None, uses default preferences.
        """
        self.preferences = preferences or Preferences()

    @staticmethod
    def is_hard_session(session: PlannedSession) -> bool:
        """
        Determine if a session is considered 'hard' (high intensity).

        A session is hard if:
        - Intent is THRESHOLD, VO2_MAX, or FTP_TEST, OR
        - Load is HIGH or VERY_HIGH

        Args:
            session: The planned session to evaluate

        Returns:
            True if the session is considered hard, False otherwise
        """
        hard_intents = {SessionIntent.THRESHOLD, SessionIntent.VO2_MAX, SessionIntent.FTP_TEST}
        hard_loads = {LoadCategory.HIGH, LoadCategory.VERY_HIGH}

        return session.intent in hard_intents or session.load in hard_loads

    @staticmethod
    def is_intensity_session(session: PlannedSession) -> bool:
        """
        Determine if a session has intensity (not recovery/rest/endurance).

        Args:
            session: The planned session to evaluate

        Returns:
            True if the session has intensity, False otherwise
        """
        no_intensity_intents = {
            SessionIntent.RECOVERY,
            SessionIntent.REST,
            SessionIntent.ENDURANCE,
        }
        return session.intent not in no_intensity_intents

    def validate_week(
        self, week: TrainingWeek, profile: Optional[UserProfile] = None
    ) -> List[ConstraintViolation]:
        """
        Validate a training week against all constraints.

        Args:
            week: The training week to validate
            profile: Optional user profile for additional context (availability, etc.)

        Returns:
            List of constraint violations (empty if all constraints satisfied)
        """
        violations: List[ConstraintViolation] = []

        # Validate max hard sessions per week
        violations.extend(self._validate_max_hard_sessions(week.sessions))

        # Validate minimum rest between hard sessions
        violations.extend(self._validate_rest_between_hard(week.sessions))

        # Validate no-intensity days
        violations.extend(self._validate_no_intensity_days(week.sessions))

        # Validate preferred hard days (warnings only)
        violations.extend(self._validate_preferred_hard_days(week.sessions))

        # Validate availability if profile provided
        if profile:
            violations.extend(self._validate_availability(week.sessions, profile))

        return violations

    def validate_sessions(
        self, sessions: List[PlannedSession], profile: Optional[UserProfile] = None
    ) -> List[ConstraintViolation]:
        """
        Validate a list of planned sessions against constraints.

        Args:
            sessions: List of planned sessions to validate
            profile: Optional user profile for additional context

        Returns:
            List of constraint violations (empty if all constraints satisfied)
        """
        violations: List[ConstraintViolation] = []

        # Validate max hard sessions per week
        violations.extend(self._validate_max_hard_sessions(sessions))

        # Validate minimum rest between hard sessions
        violations.extend(self._validate_rest_between_hard(sessions))

        # Validate no-intensity days
        violations.extend(self._validate_no_intensity_days(sessions))

        # Validate preferred hard days (warnings only)
        violations.extend(self._validate_preferred_hard_days(sessions))

        # Validate availability if profile provided
        if profile:
            violations.extend(self._validate_availability(sessions, profile))

        return violations

    def _validate_max_hard_sessions(
        self, sessions: List[PlannedSession]
    ) -> List[ConstraintViolation]:
        """Validate maximum hard sessions per week constraint."""
        violations: List[ConstraintViolation] = []

        hard_sessions = [s for s in sessions if self.is_hard_session(s)]
        hard_count = len(hard_sessions)

        if hard_count > self.preferences.max_hard_sessions_per_week:
            hard_indices = [
                i for i, s in enumerate(sessions) if self.is_hard_session(s)
            ]
            violations.append(
                ConstraintViolation(
                    rule_name="max_hard_sessions_per_week",
                    message=(
                        f"Too many hard sessions: {hard_count} found, "
                        f"maximum allowed is {self.preferences.max_hard_sessions_per_week}. "
                        f"Hard sessions: {[_get_enum_value(s.intent) for s in hard_sessions]}"
                    ),
                    severity="error",
                    affected_sessions=hard_indices,
                )
            )

        return violations

    def _validate_rest_between_hard(
        self, sessions: List[PlannedSession]
    ) -> List[ConstraintViolation]:
        """Validate minimum rest days between hard sessions."""
        violations: List[ConstraintViolation] = []

        if self.preferences.min_rest_days_between_hard == 0:
            return violations  # No constraint if 0

        hard_sessions = [
            (i, s) for i, s in enumerate(sessions) if self.is_hard_session(s)
        ]

        for idx in range(len(hard_sessions) - 1):
            current_idx, current_session = hard_sessions[idx]
            next_idx, next_session = hard_sessions[idx + 1]

            current_day = current_session.day_of_week
            next_day = next_session.day_of_week

            # Calculate days between, handling week wrap-around
            if next_day > current_day:
                days_between = next_day - current_day
            else:
                # Wrapped around (e.g., Sunday 6 to Monday 0)
                days_between = (7 - current_day) + next_day

            # Check if we have enough rest days (days_between should be > min_rest_days)
            # e.g., if min_rest_days=1, we need at least 2 days between (Mon -> Wed)
            if days_between <= self.preferences.min_rest_days_between_hard:
                violations.append(
                    ConstraintViolation(
                        rule_name="min_rest_days_between_hard",
                        message=(
                            f"Insufficient rest between hard sessions: "
                            f"{days_between} day(s) between {_get_enum_value(current_session.intent)} "
                            f"(day {current_session.day_of_week}) and "
                            f"{_get_enum_value(next_session.intent)} (day {next_session.day_of_week}). "
                            f"Minimum required: {self.preferences.min_rest_days_between_hard + 1} day(s)"
                        ),
                        severity="error",
                        affected_sessions=[current_idx, next_idx],
                    )
                )

        return violations

    def _validate_no_intensity_days(
        self, sessions: List[PlannedSession]
    ) -> List[ConstraintViolation]:
        """Validate no-intensity days constraint."""
        violations: List[ConstraintViolation] = []

        if not self.preferences.no_intensity_days:
            return violations  # No constraint if empty

        for session in sessions:
            if (
                session.day_of_week in self.preferences.no_intensity_days
                and self.is_intensity_session(session)
            ):
                violations.append(
                    ConstraintViolation(
                        rule_name="no_intensity_days",
                        message=(
                            f"Intensity session '{_get_enum_value(session.intent)}' scheduled on "
                            f"day {session.day_of_week} (no intensity allowed). "
                            f"Only recovery, rest, or endurance sessions are allowed."
                        ),
                        severity="error",
                        affected_sessions=[sessions.index(session)],
                    )
                )

        return violations

    def _validate_preferred_hard_days(
        self, sessions: List[PlannedSession]
    ) -> List[ConstraintViolation]:
        """Validate preferred hard days (warnings only, not errors)."""
        violations: List[ConstraintViolation] = []

        if not self.preferences.preferred_hard_days:
            return violations  # No preference if empty

        hard_sessions = [s for s in sessions if self.is_hard_session(s)]
        non_preferred_hard = [
            s
            for s in hard_sessions
            if s.day_of_week not in self.preferences.preferred_hard_days
        ]

        if non_preferred_hard:
            non_preferred_indices = [
                i
                for i, s in enumerate(sessions)
                if s in non_preferred_hard
            ]
            violations.append(
                ConstraintViolation(
                    rule_name="preferred_hard_days",
                    message=(
                        f"Hard sessions scheduled on non-preferred days: "
                        f"{[_get_enum_value(s.intent) + ' (day ' + str(s.day_of_week) + ')' for s in non_preferred_hard]}. "
                        f"Preferred days: {self.preferences.preferred_hard_days}"
                    ),
                    severity="warning",
                    affected_sessions=non_preferred_indices,
                )
            )

        return violations

    def _validate_availability(
        self, sessions: List[PlannedSession], profile: UserProfile
    ) -> List[ConstraintViolation]:
        """Validate that sessions are scheduled on available days."""
        violations: List[ConstraintViolation] = []

        available_days = set(profile.availability.available_days)
        unavailable_sessions = [
            s for s in sessions if s.day_of_week not in available_days
        ]

        if unavailable_sessions:
            unavailable_indices = [
                i for i, s in enumerate(sessions) if s in unavailable_sessions
            ]
            violations.append(
                ConstraintViolation(
                    rule_name="availability",
                    message=(
                        f"Sessions scheduled on unavailable days: "
                        f"{[_get_enum_value(s.intent) + ' (day ' + str(s.day_of_week) + ')' for s in unavailable_sessions]}. "
                        f"Available days: {sorted(available_days)}"
                    ),
                    severity="error",
                    affected_sessions=unavailable_indices,
                )
            )

        return violations
