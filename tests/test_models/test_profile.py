"""Tests for profile models."""

import pytest
from datetime import date

from opencyclecoach.models.profile import (
    Athlete,
    Availability,
    ExperienceLevel,
    Goal,
    GoalType,
    Preferences,
    UserProfile,
)


class TestAthlete:
    """Test suite for Athlete model."""

    def test_athlete_creation(self):
        """Test basic athlete creation."""
        athlete = Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)
        assert athlete.ftp == 250
        assert athlete.experience_level == ExperienceLevel.INTERMEDIATE
        assert athlete.weight_kg is None

    def test_athlete_with_weight(self):
        """Test athlete with weight."""
        athlete = Athlete(
            ftp=300, weight_kg=70.0, experience_level=ExperienceLevel.ADVANCED
        )
        assert athlete.ftp == 300
        assert athlete.weight_kg == 70.0
        assert athlete.wkg == pytest.approx(300 / 70.0, rel=1e-6)

    def test_athlete_wkg_property(self):
        """Test watts per kilogram calculation."""
        athlete = Athlete(ftp=250, weight_kg=65.0, experience_level=ExperienceLevel.INTERMEDIATE)
        assert athlete.wkg == pytest.approx(250 / 65.0, rel=1e-6)

    def test_athlete_wkg_none(self):
        """Test wkg returns None when weight is not set."""
        athlete = Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)
        assert athlete.wkg is None

    def test_athlete_validation(self):
        """Test athlete validation."""
        with pytest.raises(ValueError):
            Athlete(ftp=0, experience_level=ExperienceLevel.BEGINNER)

        with pytest.raises(ValueError):
            Athlete(ftp=250, weight_kg=-10, experience_level=ExperienceLevel.BEGINNER)


class TestGoal:
    """Test suite for Goal model."""

    def test_goal_creation(self):
        """Test basic goal creation."""
        goal = Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12)
        assert goal.type == GoalType.FTP_IMPROVEMENT
        assert goal.time_horizon_weeks == 12
        assert goal.target_event_date is None
        assert goal.description is None

    def test_goal_with_event_date(self):
        """Test goal with event date."""
        event_date = date(2024, 6, 15)
        goal = Goal(
            type=GoalType.EVENT_PREPARATION,
            time_horizon_weeks=20,
            target_event_date=event_date,
        )
        assert goal.target_event_date == event_date

    def test_goal_validation(self):
        """Test goal validation."""
        with pytest.raises(ValueError):
            Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=0)


class TestAvailability:
    """Test suite for Availability model."""

    def test_availability_creation(self):
        """Test basic availability creation."""
        availability = Availability(
            days_per_week=5, hours_per_week=10.0, available_days=[0, 1, 2, 3, 4]
        )
        assert availability.days_per_week == 5
        assert availability.hours_per_week == 10.0
        assert availability.available_days == [0, 1, 2, 3, 4]
        assert availability.preferred_long_ride_day is None

    def test_availability_with_preferred_day(self):
        """Test availability with preferred long ride day."""
        availability = Availability(
            days_per_week=6,
            hours_per_week=12.0,
            available_days=[0, 1, 2, 3, 4, 5],
            preferred_long_ride_day=5,  # Saturday
        )
        assert availability.preferred_long_ride_day == 5

    def test_availability_validation(self):
        """Test availability validation."""
        with pytest.raises(ValueError):
            Availability(days_per_week=0, hours_per_week=10.0, available_days=[0, 1, 2])

        with pytest.raises(ValueError):
            Availability(days_per_week=8, hours_per_week=10.0, available_days=[0, 1, 2])

        with pytest.raises(ValueError):
            Availability(days_per_week=5, hours_per_week=-5.0, available_days=[0, 1, 2])


class TestPreferences:
    """Test suite for Preferences model."""

    def test_preferences_creation(self):
        """Test basic preferences creation."""
        prefs = Preferences()
        assert prefs.no_intensity_days == []
        assert prefs.preferred_hard_days == []
        assert prefs.max_hard_sessions_per_week == 2
        assert prefs.min_rest_days_between_hard == 1

    def test_preferences_custom(self):
        """Test custom preferences."""
        prefs = Preferences(
            no_intensity_days=[0, 6],
            preferred_hard_days=[1, 3],
            max_hard_sessions_per_week=3,
            min_rest_days_between_hard=2,
        )
        assert prefs.no_intensity_days == [0, 6]
        assert prefs.preferred_hard_days == [1, 3]
        assert prefs.max_hard_sessions_per_week == 3
        assert prefs.min_rest_days_between_hard == 2

    def test_preferences_validation(self):
        """Test preferences validation."""
        with pytest.raises(ValueError):
            Preferences(max_hard_sessions_per_week=-1)

        with pytest.raises(ValueError):
            Preferences(max_hard_sessions_per_week=8)

        with pytest.raises(ValueError):
            Preferences(min_rest_days_between_hard=-1)


class TestUserProfile:
    """Test suite for UserProfile model."""

    @pytest.fixture
    def sample_athlete(self):
        """Create a sample athlete."""
        return Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)

    @pytest.fixture
    def sample_goal(self):
        """Create a sample goal."""
        return Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12)

    @pytest.fixture
    def sample_availability(self):
        """Create a sample availability."""
        return Availability(
            days_per_week=5, hours_per_week=10.0, available_days=[0, 1, 2, 3, 4]
        )

    def test_user_profile_creation(
        self, sample_athlete, sample_goal, sample_availability
    ):
        """Test basic user profile creation."""
        profile = UserProfile(
            user_id="test_user",
            athlete=sample_athlete,
            goal=sample_goal,
            availability=sample_availability,
        )
        assert profile.user_id == "test_user"
        assert profile.athlete == sample_athlete
        assert profile.goal == sample_goal
        assert profile.availability == sample_availability
        assert profile.preferences is not None  # Default preferences

    def test_user_profile_with_preferences(
        self, sample_athlete, sample_goal, sample_availability
    ):
        """Test user profile with custom preferences."""
        custom_prefs = Preferences(max_hard_sessions_per_week=3)
        profile = UserProfile(
            user_id="test_user",
            athlete=sample_athlete,
            goal=sample_goal,
            availability=sample_availability,
            preferences=custom_prefs,
        )
        assert profile.preferences.max_hard_sessions_per_week == 3

    def test_user_profile_serialization(
        self, sample_athlete, sample_goal, sample_availability
    ):
        """Test user profile JSON serialization."""
        profile = UserProfile(
            user_id="test_user",
            athlete=sample_athlete,
            goal=sample_goal,
            availability=sample_availability,
        )
        # Test that model can be serialized
        data = profile.model_dump(mode="json")
        assert data["user_id"] == "test_user"
        assert data["athlete"]["ftp"] == 250

        # Test that model can be deserialized
        restored = UserProfile.model_validate(data)
        assert restored.user_id == profile.user_id
        assert restored.athlete.ftp == profile.athlete.ftp
