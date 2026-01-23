"""User profile models including athlete data, goals, and preferences."""

from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import date as date_type
else:
    date_type = date
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ExperienceLevel(str, Enum):
    """Athlete experience level."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    ELITE = "elite"


class GoalType(str, Enum):
    """Training goal types."""

    FTP_IMPROVEMENT = "ftp_improvement"
    ENDURANCE = "endurance"
    RACING = "racing"
    GENERAL_FITNESS = "general_fitness"
    EVENT_PREPARATION = "event_preparation"


class Goal(BaseModel):
    """Training goal configuration."""

    type: GoalType = Field(..., description="Type of training goal")
    target_event_date: Optional[date_type] = Field(None, description="Target event date if applicable")
    time_horizon_weeks: int = Field(..., ge=1, description="Training plan duration in weeks")
    description: Optional[str] = Field(None, description="Optional goal description")


class Availability(BaseModel):
    """Athlete availability configuration."""

    days_per_week: int = Field(..., ge=1, le=7, description="Number of training days per week")
    hours_per_week: float = Field(..., ge=0.0, description="Total hours available per week")
    available_days: List[int] = Field(
        ..., description="List of weekday numbers (0=Monday, 6=Sunday)"
    )
    preferred_long_ride_day: Optional[int] = Field(
        None, description="Preferred day for long ride (0=Monday, 6=Sunday)"
    )


class Preferences(BaseModel):
    """Athlete preferences for training plan."""

    no_intensity_days: List[int] = Field(
        default_factory=list,
        description="Days where no intensity is allowed (0=Monday, 6=Sunday)",
    )
    preferred_hard_days: List[int] = Field(
        default_factory=list,
        description="Preferred days for hard sessions (0=Monday, 6=Sunday)",
    )
    max_hard_sessions_per_week: int = Field(
        default=2, ge=0, le=7, description="Maximum hard sessions per week"
    )
    min_rest_days_between_hard: int = Field(
        default=1, ge=0, description="Minimum rest days between hard sessions"
    )


class Athlete(BaseModel):
    """Athlete physical and performance data."""

    ftp: int = Field(..., gt=0, description="Functional Threshold Power in watts")
    weight_kg: Optional[float] = Field(None, gt=0, description="Weight in kilograms")
    experience_level: ExperienceLevel = Field(..., description="Athlete experience level")
    zones: Optional[dict] = Field(
        None, description="Custom power zones (Zone 1-7) if different from standard"
    )

    @property
    def wkg(self) -> Optional[float]:
        """Calculate watts per kilogram."""
        if self.weight_kg:
            return self.ftp / self.weight_kg
        return None


class UserProfile(BaseModel):
    """Complete user profile with athlete data, goals, availability, and preferences."""

    user_id: str = Field(..., description="Unique user identifier")
    athlete: Athlete = Field(..., description="Athlete data")
    goal: Goal = Field(..., description="Training goal")
    availability: Availability = Field(..., description="Availability constraints")
    preferences: Preferences = Field(
        default_factory=Preferences, description="Training preferences"
    )

    model_config = ConfigDict(
        # Dates are serialized to ISO format by default in Pydantic v2
        use_enum_values=True,
    )
