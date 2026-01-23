"""Tests for constraint engine."""

from datetime import date

import pytest

from opencyclecoach.engines.constraints import ConstraintEngine, ConstraintViolation
from opencyclecoach.models.plan import LoadCategory, PlannedSession, SessionIntent, TrainingWeek
from opencyclecoach.models.profile import (
    Athlete,
    Availability,
    ExperienceLevel,
    Goal,
    GoalType,
    Preferences,
    UserProfile,
)


class TestConstraintEngine:
    """Test suite for ConstraintEngine."""

    def test_is_hard_session_by_intent(self):
        """Test that hard intents are identified correctly."""
        engine = ConstraintEngine()

        # Hard sessions by intent
        assert engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.MODERATE,
            )
        )
        assert engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.MODERATE,
            )
        )
        assert engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.FTP_TEST,
                duration_minutes=20,
                load=LoadCategory.MODERATE,
            )
        )

        # Not hard sessions
        assert not engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=120,
                load=LoadCategory.LOW,
            )
        )
        assert not engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.RECOVERY,
                duration_minutes=30,
                load=LoadCategory.LOW,
            )
        )

    def test_is_hard_session_by_load(self):
        """Test that high load sessions are identified correctly."""
        engine = ConstraintEngine()

        # Hard sessions by load
        assert engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            )
        )
        assert engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=60,
                load=LoadCategory.VERY_HIGH,
            )
        )

        # Not hard by load
        assert not engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=60,
                load=LoadCategory.LOW,
            )
        )
        assert not engine.is_hard_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=60,
                load=LoadCategory.MODERATE,
            )
        )

    def test_is_intensity_session(self):
        """Test that intensity sessions are identified correctly."""
        engine = ConstraintEngine()

        # Intensity sessions
        assert engine.is_intensity_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            )
        )
        assert engine.is_intensity_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            )
        )

        # No intensity sessions
        assert not engine.is_intensity_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.RECOVERY,
                duration_minutes=30,
                load=LoadCategory.LOW,
            )
        )
        assert not engine.is_intensity_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.REST,
                duration_minutes=1,  # REST sessions need duration > 0 for validation
                load=LoadCategory.LOW,
            )
        )
        assert not engine.is_intensity_session(
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=120,
                load=LoadCategory.LOW,
            )
        )

    def test_validate_max_hard_sessions_pass(self):
        """Test that valid hard session count passes."""
        preferences = Preferences(max_hard_sessions_per_week=2)
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=2,
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=4,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=120,
                load=LoadCategory.LOW,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 0

    def test_validate_max_hard_sessions_fail(self):
        """Test that too many hard sessions are caught."""
        preferences = Preferences(max_hard_sessions_per_week=2)
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=2,
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=4,
                intent=SessionIntent.FTP_TEST,
                duration_minutes=20,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 1
        assert violations[0].rule_name == "max_hard_sessions_per_week"
        assert violations[0].severity == "error"
        assert len(violations[0].affected_sessions) == 3

    def test_validate_rest_between_hard_pass(self):
        """Test that sufficient rest between hard sessions passes."""
        preferences = Preferences(min_rest_days_between_hard=1)
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=2,  # 2 days later (Monday -> Wednesday)
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 0

    def test_validate_rest_between_hard_fail(self):
        """Test that insufficient rest between hard sessions is caught."""
        preferences = Preferences(min_rest_days_between_hard=1)
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=1,  # Only 1 day later (Monday -> Tuesday)
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 1
        assert violations[0].rule_name == "min_rest_days_between_hard"
        assert violations[0].severity == "error"

    def test_validate_rest_between_hard_zero_rest(self):
        """Test that zero rest requirement allows back-to-back hard sessions."""
        preferences = Preferences(min_rest_days_between_hard=0)
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=1,  # Next day
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 0

    def test_validate_rest_between_hard_week_wrap_around(self):
        """Test rest calculation with week wrap-around (Sunday to Monday)."""
        preferences = Preferences(min_rest_days_between_hard=1)
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=6,  # Sunday
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=0,  # Monday (next day, wrapped around)
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 1  # Should fail - only 1 day rest
        assert violations[0].rule_name == "min_rest_days_between_hard"

    def test_validate_rest_between_hard_week_wrap_around_pass(self):
        """Test rest calculation with week wrap-around that passes."""
        preferences = Preferences(min_rest_days_between_hard=1)
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=5,  # Saturday
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=1,  # Tuesday (2 days later with wrap-around)
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 0  # Should pass - 2 days rest

    def test_validate_no_intensity_days_pass(self):
        """Test that no intensity on restricted days passes."""
        preferences = Preferences(no_intensity_days=[0, 6])  # Monday and Sunday
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.RECOVERY,  # No intensity
                duration_minutes=30,
                load=LoadCategory.LOW,
            ),
            PlannedSession(
                day_of_week=6,
                intent=SessionIntent.ENDURANCE,  # No intensity
                duration_minutes=120,
                load=LoadCategory.LOW,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 0

    def test_validate_no_intensity_days_fail(self):
        """Test that intensity on restricted days is caught."""
        preferences = Preferences(no_intensity_days=[0, 6])  # Monday and Sunday
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,  # Intensity!
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=6,
                intent=SessionIntent.VO2_MAX,  # Intensity!
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 2
        assert all(v.rule_name == "no_intensity_days" for v in violations)
        assert all(v.severity == "error" for v in violations)

    def test_validate_preferred_hard_days_warning(self):
        """Test that hard sessions on non-preferred days generate warnings."""
        preferences = Preferences(
            preferred_hard_days=[1, 3],  # Tuesday and Thursday
            min_rest_days_between_hard=1,  # Need at least 1 rest day between
        )
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,  # Monday - not preferred, but spaced properly from Tuesday
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=3,  # Thursday - preferred, and properly spaced (Mon->Thu = 3 days)
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 1
        assert violations[0].rule_name == "preferred_hard_days"
        assert violations[0].severity == "warning"

    def test_validate_preferred_hard_days_no_warning(self):
        """Test that hard sessions on preferred days don't generate warnings."""
        preferences = Preferences(preferred_hard_days=[1, 3])  # Tuesday and Thursday
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=1,  # Tuesday - preferred
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=3,  # Thursday - preferred
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) == 0

    def test_validate_availability_pass(self):
        """Test that sessions on available days pass."""
        profile = UserProfile(
            user_id="test",
            athlete=Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE),
            goal=Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12),
            availability=Availability(
                days_per_week=5,
                hours_per_week=10.0,
                available_days=[0, 1, 2, 3, 4],  # Mon-Fri
            ),
        )
        engine = ConstraintEngine(profile.preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=2,
                intent=SessionIntent.ENDURANCE,
                duration_minutes=120,
                load=LoadCategory.LOW,
            ),
        ]

        violations = engine.validate_sessions(sessions, profile)
        assert len(violations) == 0

    def test_validate_availability_fail(self):
        """Test that sessions on unavailable days are caught."""
        profile = UserProfile(
            user_id="test",
            athlete=Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE),
            goal=Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12),
            availability=Availability(
                days_per_week=5,
                hours_per_week=10.0,
                available_days=[0, 1, 2, 3, 4],  # Mon-Fri
            ),
        )
        engine = ConstraintEngine(profile.preferences)

        sessions = [
            PlannedSession(
                day_of_week=5,  # Saturday - not available
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=6,  # Sunday - not available
                intent=SessionIntent.ENDURANCE,
                duration_minutes=120,
                load=LoadCategory.LOW,
            ),
        ]

        violations = engine.validate_sessions(sessions, profile)
        assert len(violations) == 1
        assert violations[0].rule_name == "availability"
        assert violations[0].severity == "error"
        assert len(violations[0].affected_sessions) == 2

    def test_validate_week(self):
        """Test validation of a complete TrainingWeek."""
        preferences = Preferences(max_hard_sessions_per_week=2)
        engine = ConstraintEngine(preferences)

        week = TrainingWeek(
            week_index=0,
            block_id="test-block",
            sessions=[
                PlannedSession(
                    day_of_week=0,
                    intent=SessionIntent.THRESHOLD,
                    duration_minutes=60,
                    load=LoadCategory.HIGH,
                ),
                PlannedSession(
                    day_of_week=2,
                    intent=SessionIntent.VO2_MAX,
                    duration_minutes=45,
                    load=LoadCategory.HIGH,
                ),
                PlannedSession(
                    day_of_week=4,
                    intent=SessionIntent.FTP_TEST,  # Third hard session!
                    duration_minutes=20,
                    load=LoadCategory.HIGH,
                ),
            ],
            total_minutes=125,
            load=LoadCategory.HIGH,
        )

        violations = engine.validate_week(week)
        assert len(violations) == 1
        assert violations[0].rule_name == "max_hard_sessions_per_week"

    def test_multiple_violations(self):
        """Test that multiple violations are all detected."""
        preferences = Preferences(
            max_hard_sessions_per_week=1,
            min_rest_days_between_hard=2,
            no_intensity_days=[0],
        )
        engine = ConstraintEngine(preferences)

        sessions = [
            PlannedSession(
                day_of_week=0,  # No intensity day
                intent=SessionIntent.THRESHOLD,  # Hard + intensity
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=1,  # Only 1 day rest
                intent=SessionIntent.VO2_MAX,  # Hard
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        violations = engine.validate_sessions(sessions)
        assert len(violations) >= 3  # Should catch all violations
        violation_rules = {v.rule_name for v in violations}
        assert "max_hard_sessions_per_week" in violation_rules
        assert "min_rest_days_between_hard" in violation_rules
        assert "no_intensity_days" in violation_rules
