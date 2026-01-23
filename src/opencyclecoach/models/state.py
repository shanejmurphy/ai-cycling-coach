"""State model for tracking training plan progress."""

from datetime import date, datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import date as date_type
else:
    date_type = date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class State(BaseModel):
    """Runtime state for tracking training plan progress."""

    current_block_id: Optional[str] = Field(
        None, description="ID of the currently active training block"
    )
    current_week_index: int = Field(
        default=0, ge=0, description="Current week index within the active block"
    )
    awaiting_ftp_test: bool = Field(
        default=False, description="Whether user is awaiting an FTP test"
    )
    last_ftp_update: Optional[datetime] = Field(
        None, description="Timestamp of last FTP update"
    )
    last_plan_generation: Optional[datetime] = Field(
        None, description="Timestamp of last plan generation"
    )
    current_block_start_date: Optional[date_type] = Field(
        None, description="Start date of current training block"
    )

    model_config = ConfigDict(
        # Dates and datetimes are serialized to ISO format by default in Pydantic v2
    )
