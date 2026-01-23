"""Block planner for generating multi-week training blocks."""

import uuid
from datetime import date, timedelta
from typing import Dict, List, Optional

from opencyclecoach.engines.week_planner import WeekPlanner
from opencyclecoach.models.plan import (
    BlockFocus,
    LoadCategory,
    PlannedSession,
    SessionIntent,
    TrainingBlock,
    TrainingWeek,
)
from opencyclecoach.models.profile import UserProfile


def _get_enum_value(enum_or_str):
    """Get the value from an enum or return the string if it's already a string."""
    if isinstance(enum_or_str, str):
        return enum_or_str
    return enum_or_str.value


class BlockPlanner:
    """Planner for generating multi-week training blocks with progression."""

    def __init__(self, week_planner: Optional[WeekPlanner] = None):
        """
        Initialize the block planner.

        Args:
            week_planner: Week planner instance. If None, creates one.
        """
        self.week_planner = week_planner or WeekPlanner()

    def plan_block(
        self,
        profile: UserProfile,
        block_focus: BlockFocus,
        start_date: Optional[date] = None,
        duration_weeks: Optional[int] = None,
        progression_type: str = "linear",
        include_deload: bool = True,
        base_hours_per_week: Optional[float] = None,
    ) -> TrainingBlock:
        """
        Generate a multi-week training block with progression.

        Args:
            profile: User profile with athlete data, goals, and preferences
            block_focus: Training block focus type (base, build, peak, etc.)
            start_date: Optional start date for the block. If None, uses today.
            duration_weeks: Block duration in weeks (3-6). If None, determined by focus.
            progression_type: Progression type ("linear", "step", "exponential")
            include_deload: Whether to include a deload/recovery week
            base_hours_per_week: Base hours per week. If None, uses profile availability.

        Returns:
            TrainingBlock with planned weeks and sessions

        Raises:
            ValueError: If inputs are invalid
        """
        # Validate inputs
        # Recovery blocks can be 2 weeks, others must be 3-6 weeks
        if duration_weeks is not None:
            if block_focus == BlockFocus.RECOVERY:
                if duration_weeks < 2 or duration_weeks > 6:
                    raise ValueError("Recovery block duration must be between 2 and 6 weeks")
            else:
                if duration_weeks < 3 or duration_weeks > 6:
                    raise ValueError("Block duration must be between 3 and 6 weeks")

        # Determine block duration
        if duration_weeks is None:
            duration_weeks = self._determine_block_duration(block_focus, profile)

        # Determine base hours per week
        if base_hours_per_week is None:
            base_hours_per_week = profile.availability.hours_per_week

        # Set start date
        if start_date is None:
            start_date = date.today()

        # Generate block ID
        block_id = str(uuid.uuid4())

        # Determine if this is a deload block
        is_deload = block_focus == BlockFocus.RECOVERY

        # Generate weeks
        weeks = self._generate_weeks(
            block_id=block_id,
            profile=profile,
            block_focus=block_focus,
            start_date=start_date,
            duration_weeks=duration_weeks,
            progression_type=progression_type,
            include_deload=include_deload and not is_deload,
            base_hours_per_week=base_hours_per_week,
            is_deload=is_deload,
        )

        return TrainingBlock(
            block_id=block_id,
            focus=block_focus,
            start_date=start_date,
            duration_weeks=duration_weeks,
            weeks=weeks,
            progression_type=progression_type,
            is_deload=is_deload,
        )

    def _determine_block_duration(
        self, block_focus: BlockFocus, profile: UserProfile
    ) -> int:
        """
        Determine appropriate block duration based on focus and experience.

        Args:
            block_focus: Training block focus
            profile: User profile

        Returns:
            Block duration in weeks (3-6)
        """
        # Base blocks: longer for beginners, shorter for advanced
        if block_focus == BlockFocus.BASE:
            exp_level = _get_enum_value(profile.athlete.experience_level)
            if exp_level in ["beginner", "intermediate"]:
                return 6
            else:
                return 4

        # Build blocks: moderate duration
        elif block_focus == BlockFocus.BUILD:
            return 4

        # Peak blocks: shorter, more intense
        elif block_focus == BlockFocus.PEAK:
            return 3

        # Recovery blocks: shorter
        elif block_focus == BlockFocus.RECOVERY:
            return 2

        # Maintenance: moderate
        elif block_focus == BlockFocus.MAINTENANCE:
            return 4

        # Default
        return 4

    def _generate_weeks(
        self,
        block_id: str,
        profile: UserProfile,
        block_focus: BlockFocus,
        start_date: date,
        duration_weeks: int,
        progression_type: str,
        include_deload: bool,
        base_hours_per_week: float,
        is_deload: bool = False,
    ) -> List[TrainingWeek]:
        """
        Generate all weeks for the block with progression.

        Args:
            block_id: Block identifier
            profile: User profile
            block_focus: Block focus type
            start_date: Block start date
            duration_weeks: Number of weeks
            progression_type: Progression type
            include_deload: Whether to include deload week
            base_hours_per_week: Base hours per week

        Returns:
            List of TrainingWeek objects
        """
        weeks: List[TrainingWeek] = []
        deload_week_index = None

        # Determine deload week position (typically last week or second-to-last)
        # For recovery blocks, all weeks are deload weeks
        if is_deload:
            deload_week_index = None  # All weeks are deload
        elif include_deload and duration_weeks >= 3:
            deload_week_index = duration_weeks - 1  # Last week
        else:
            deload_week_index = None

        # Calculate weekly target minutes with progression
        weekly_targets = self._calculate_weekly_targets(
            base_hours_per_week=base_hours_per_week,
            duration_weeks=duration_weeks,
            progression_type=progression_type,
            block_focus=block_focus,
            deload_week_index=deload_week_index,
        )

        # Generate each week
        current_date = start_date
        for week_index in range(duration_weeks):
            # Calculate week start date (Monday)
            week_start = self._get_week_start(current_date)

            # Determine if this is a deload week
            # For recovery blocks (is_deload=True), all weeks are deload weeks
            is_deload_week = is_deload or (deload_week_index is not None and week_index == deload_week_index)

            # Get target minutes for this week
            target_minutes = weekly_targets[week_index]

            # Plan sessions for this week
            sessions = self.week_planner.plan_week(
                target_minutes=target_minutes,
                available_days=profile.availability.available_days,
                week_index=week_index,
                profile=profile,
                block_focus=_get_enum_value(block_focus) if not is_deload_week else "recovery",
            )

            # Add dates to sessions
            sessions = self._add_dates_to_sessions(sessions, week_start)

            # Calculate total minutes and load category
            total_minutes = sum(s.duration_minutes for s in sessions)
            week_load = self._calculate_week_load(sessions, is_deload_week)

            # Create training week
            week = TrainingWeek(
                week_index=week_index,
                block_id=block_id,
                start_date=week_start,
                sessions=sessions,
                total_minutes=total_minutes,
                load=week_load,
            )

            weeks.append(week)

            # Move to next week
            current_date = week_start + timedelta(days=7)

        return weeks

    def _calculate_weekly_targets(
        self,
        base_hours_per_week: float,
        duration_weeks: int,
        progression_type: str,
        block_focus: BlockFocus,
        deload_week_index: Optional[int],
    ) -> List[int]:
        """
        Calculate target minutes for each week with progression.

        Args:
            base_hours_per_week: Base hours per week
            duration_weeks: Number of weeks
            progression_type: Progression type ("linear", "step", "exponential")
            block_focus: Block focus type
            deload_week_index: Index of deload week (if any)

        Returns:
            List of target minutes per week
        """
        base_minutes = int(base_hours_per_week * 60)

        # Determine progression parameters based on focus
        if block_focus == BlockFocus.BASE:
            # Base: moderate progression, focus on volume
            max_increase = 0.15  # 15% increase over block
        elif block_focus == BlockFocus.BUILD:
            # Build: moderate progression, focus on intensity
            max_increase = 0.20  # 20% increase
        elif block_focus == BlockFocus.PEAK:
            # Peak: less volume progression, more intensity
            max_increase = 0.10  # 10% increase
        elif block_focus == BlockFocus.RECOVERY:
            # Recovery: decrease volume
            max_increase = -0.30  # 30% decrease
        else:
            # Maintenance: minimal progression
            max_increase = 0.05  # 5% increase

        targets: List[int] = []

        for week_index in range(duration_weeks):
            # Deload week: reduce volume significantly
            if week_index == deload_week_index:
                targets.append(int(base_minutes * 0.6))  # 40% reduction
                continue

            # Calculate progression factor
            if progression_type == "linear":
                # Linear progression: steady increase
                progress = week_index / max(duration_weeks - 1, 1)
                factor = 1.0 + (max_increase * progress)

            elif progression_type == "step":
                # Step progression: increase every 2 weeks
                steps = week_index // 2
                factor = 1.0 + (max_increase * steps / max((duration_weeks // 2), 1))

            elif progression_type == "exponential":
                # Exponential progression: faster increase
                progress = week_index / max(duration_weeks - 1, 1)
                factor = 1.0 + (max_increase * (progress ** 1.5))

            else:
                # Default: linear
                progress = week_index / max(duration_weeks - 1, 1)
                factor = 1.0 + (max_increase * progress)

            # Apply factor
            target = int(base_minutes * factor)
            targets.append(max(target, 30))  # Minimum 30 minutes

        return targets

    def _get_week_start(self, date_obj: date) -> date:
        """
        Get the Monday (week start) for a given date.

        Args:
            date_obj: Any date in the week

        Returns:
            Monday date of that week
        """
        # weekday() returns 0 for Monday, 6 for Sunday
        days_since_monday = date_obj.weekday()
        return date_obj - timedelta(days=days_since_monday)

    def _add_dates_to_sessions(
        self, sessions: List[PlannedSession], week_start: date
    ) -> List[PlannedSession]:
        """
        Add specific dates to sessions based on week start and day of week.

        Args:
            sessions: List of planned sessions
            week_start: Monday date of the week

        Returns:
            List of sessions with dates added
        """
        dated_sessions = []
        for session in sessions:
            session_date = week_start + timedelta(days=session.day_of_week)
            dated_session = session.model_copy(update={"date": session_date})
            dated_sessions.append(dated_session)
        return dated_sessions

    def _calculate_week_load(
        self, sessions: List[PlannedSession], is_deload: bool
    ) -> LoadCategory:
        """
        Calculate overall load category for a week.

        Args:
            sessions: List of sessions in the week
            is_deload: Whether this is a deload week

        Returns:
            LoadCategory for the week
        """
        if is_deload:
            return LoadCategory.LOW

        # Count hard sessions
        hard_sessions = [
            s
            for s in sessions
            if _get_enum_value(s.intent) in ["threshold", "vo2_max", "ftp_test"]
            or s.load in [LoadCategory.HIGH, LoadCategory.VERY_HIGH]
        ]

        # Count total minutes
        total_minutes = sum(s.duration_minutes for s in sessions)

        # Determine load based on hard sessions and volume
        if len(hard_sessions) >= 3 or total_minutes > 600:
            return LoadCategory.VERY_HIGH
        elif len(hard_sessions) == 2 or total_minutes > 450:
            return LoadCategory.HIGH
        elif len(hard_sessions) == 1 or total_minutes > 300:
            return LoadCategory.MODERATE
        else:
            return LoadCategory.LOW
