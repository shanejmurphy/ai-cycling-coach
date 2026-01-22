"""Workout models including workout steps and structure."""

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class StepType(str, Enum):
    """Types of workout steps."""

    WARMUP = "warmup"
    INTERVAL = "interval"
    RECOVERY = "recovery"
    COOLDOWN = "cooldown"
    STEADY = "steady"


class WorkoutStep(BaseModel):
    """A single step within a workout (e.g., warmup, interval, cooldown)."""

    step_type: StepType = Field(..., description="Type of workout step")
    duration_seconds: int = Field(..., gt=0, description="Duration of step in seconds")
    power_target_watts: Optional[int] = Field(
        None, ge=0, description="Target power in watts (None for free ride)"
    )
    power_target_percent_ftp: Optional[float] = Field(
        None, ge=0, le=200, description="Target power as percentage of FTP"
    )
    cadence_target: Optional[int] = Field(
        None, ge=0, le=200, description="Target cadence in RPM"
    )
    description: Optional[str] = Field(None, description="Optional step description")

    def get_power_watts(self, ftp: int) -> Optional[int]:
        """Calculate power in watts from FTP percentage if needed."""
        if self.power_target_watts is not None:
            return self.power_target_watts
        if self.power_target_percent_ftp is not None:
            return int(self.power_target_percent_ftp * ftp / 100)
        return None


class Workout(BaseModel):
    """Complete workout with multiple steps."""

    name: str = Field(..., description="Workout name")
    description: Optional[str] = Field(None, description="Workout description")
    steps: List[WorkoutStep] = Field(..., min_length=1, description="Workout steps in order")
    total_duration_seconds: int = Field(..., gt=0, description="Total workout duration in seconds")

    def validate_duration(self) -> bool:
        """Validate that step durations sum to total duration."""
        total = sum(step.duration_seconds for step in self.steps)
        return total == self.total_duration_seconds

    model_config = ConfigDict(
        use_enum_values=True,
    )
