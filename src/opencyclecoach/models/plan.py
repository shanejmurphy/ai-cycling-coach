"""Training plan models including blocks, weeks, and sessions."""

from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import date as date_type
else:
    date_type = date  # type: ignore
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SessionIntent(str, Enum):
    """Training session intent/types."""

    ENDURANCE = "endurance"
    THRESHOLD = "threshold"
    VO2_MAX = "vo2_max"
    FTP_TEST = "ftp_test"
    RECOVERY = "recovery"
    REST = "rest"


class LoadCategory(str, Enum):
    """Training load categories."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"


class PlannedSession(BaseModel):
    """A planned training session within a week."""

    day_of_week: int = Field(..., ge=0, le=6, description="Day of week (0=Monday, 6=Sunday)")
    date: Optional[date_type] = Field(None, description="Specific date for this session")
    intent: SessionIntent = Field(..., description="Training intent/session type")
    duration_minutes: int = Field(..., gt=0, description="Planned duration in minutes")
    load: LoadCategory = Field(..., description="Training load category")
    workout_id: Optional[str] = Field(
        None, description="Reference to generated workout if available"
    )

    model_config = ConfigDict(
        # Dates are serialized to ISO format by default in Pydantic v2
        use_enum_values=True,
    )


class TrainingWeek(BaseModel):
    """A single week within a training block."""

    week_index: int = Field(..., ge=0, description="Week index within the block (0-based)")
    block_id: str = Field(..., description="ID of the parent training block")
    start_date: Optional[date_type] = Field(None, description="Week start date")
    sessions: List[PlannedSession] = Field(
        default_factory=list, description="Planned sessions for this week"
    )
    total_minutes: int = Field(..., ge=0, description="Total training minutes for the week")
    load: LoadCategory = Field(..., description="Overall week load category")

    model_config = ConfigDict(
        # Dates are serialized to ISO format by default in Pydantic v2
        use_enum_values=True,
    )


class BlockFocus(str, Enum):
    """Training block focus types."""

    BASE = "base"
    BUILD = "build"
    PEAK = "peak"
    RECOVERY = "recovery"
    MAINTENANCE = "maintenance"


class TrainingBlock(BaseModel):
    """A multi-week training block (typically 3-6 weeks)."""

    block_id: str = Field(..., description="Unique block identifier")
    focus: BlockFocus = Field(..., description="Training block focus")
    start_date: Optional[date_type] = Field(None, description="Block start date")
    duration_weeks: int = Field(..., ge=1, le=12, description="Block duration in weeks")
    weeks: List[TrainingWeek] = Field(
        default_factory=list, description="Weeks within this block"
    )
    progression_type: str = Field(
        default="linear", description="Progression type (linear, step, etc.)"
    )
    is_deload: bool = Field(
        default=False, description="Whether this is a deload/recovery block"
    )

    model_config = ConfigDict(
        # Dates are serialized to ISO format by default in Pydantic v2
        use_enum_values=True,
    )
