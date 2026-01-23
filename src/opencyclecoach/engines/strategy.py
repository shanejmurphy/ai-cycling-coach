"""Strategy engine for selecting training focus and progression."""

from datetime import date
from typing import Optional

from opencyclecoach.models.plan import BlockFocus
from opencyclecoach.models.profile import ExperienceLevel, GoalType, UserProfile
from pydantic import BaseModel, Field


class StrategyConfig(BaseModel):
    """Configuration for training strategy output."""

    block_focus: BlockFocus = Field(..., description="Training block focus type")
    progression_type: str = Field(
        default="linear", description="Progression type (linear, step, exponential)"
    )
    duration_weeks: Optional[int] = Field(
        None, ge=1, le=12, description="Block duration in weeks (if None, auto-determined)"
    )
    base_hours_per_week: Optional[float] = Field(
        None, ge=0.0, description="Base hours per week (if None, uses profile availability)"
    )
    include_deload: bool = Field(
        default=True, description="Whether to include a deload/recovery week"
    )
    load_ramp_rate: float = Field(
        default=0.05,
        ge=-0.5,
        le=0.5,
        description="Weekly load ramp rate as a decimal (e.g., 0.05 = 5% per week, negative for recovery)",
    )


class StrategyEngine:
    """Engine for selecting training focus, progression strategy, and load ramp rate."""

    def generate_strategy(
        self,
        profile: UserProfile,
        current_week_in_plan: int = 0,
        total_plan_weeks: Optional[int] = None,
    ) -> StrategyConfig:
        """
        Generate a training strategy configuration based on profile and context.

        Args:
            profile: User profile with athlete data, goals, and preferences
            current_week_in_plan: Current week index in the overall training plan (0-based)
            total_plan_weeks: Total weeks in the training plan (if None, uses goal time_horizon_weeks)

        Returns:
            StrategyConfig with focus, progression, and load parameters
        """
        # Use goal time horizon if total_plan_weeks not provided
        if total_plan_weeks is None:
            total_plan_weeks = profile.goal.time_horizon_weeks

        # Select training focus based on goal and time horizon
        block_focus = self.select_focus(
            goal_type=profile.goal.type,
            time_horizon_weeks=total_plan_weeks,
            current_week=current_week_in_plan,
            target_event_date=profile.goal.target_event_date,
        )

        # Determine progression strategy
        progression_type = self.determine_progression(
            experience_level=profile.athlete.experience_level,
            block_focus=block_focus,
        )

        # Calculate load ramp rate
        load_ramp_rate = self.calculate_load_ramp_rate(
            experience_level=profile.athlete.experience_level,
            block_focus=block_focus,
        )

        # Determine block duration (can be overridden by BlockPlanner)
        duration_weeks = self._suggest_block_duration(
            block_focus=block_focus,
            experience_level=profile.athlete.experience_level,
        )

        # Base hours per week (uses profile availability by default)
        base_hours_per_week = profile.availability.hours_per_week

        # Include deload for blocks longer than 3 weeks
        include_deload = duration_weeks >= 3

        return StrategyConfig(
            block_focus=block_focus,
            progression_type=progression_type,
            duration_weeks=duration_weeks,
            base_hours_per_week=base_hours_per_week,
            include_deload=include_deload,
            load_ramp_rate=load_ramp_rate,
        )

    def select_focus(
        self,
        goal_type: GoalType,
        time_horizon_weeks: int,
        current_week: int = 0,
        target_event_date: Optional[date] = None,
    ) -> BlockFocus:
        """
        Select training block focus based on goal and time horizon.

        Args:
            goal_type: Type of training goal
            time_horizon_weeks: Total training plan duration in weeks
            current_week: Current week in the plan (0-based)
            target_event_date: Optional target event date

        Returns:
            BlockFocus enum value
        """
        # Calculate progress through plan (0.0 to 1.0)
        progress = current_week / max(time_horizon_weeks, 1)

        # Determine focus based on goal type and plan progress
        if goal_type == GoalType.FTP_IMPROVEMENT:
            # FTP improvement: base → build → peak progression
            if progress < 0.4:
                return BlockFocus.BASE
            elif progress < 0.75:
                return BlockFocus.BUILD
            else:
                return BlockFocus.PEAK

        elif goal_type == GoalType.ENDURANCE:
            # Endurance: mostly base, some build
            if progress < 0.7:
                return BlockFocus.BASE
            else:
                return BlockFocus.BUILD

        elif goal_type == GoalType.RACING:
            # Racing: build → peak progression
            if progress < 0.5:
                return BlockFocus.BUILD
            else:
                return BlockFocus.PEAK

        elif goal_type == GoalType.EVENT_PREPARATION:
            # Event preparation: base → build → peak with event timing
            if progress < 0.3:
                return BlockFocus.BASE
            elif progress < 0.7:
                return BlockFocus.BUILD
            else:
                return BlockFocus.PEAK

        elif goal_type == GoalType.GENERAL_FITNESS:
            # General fitness: balanced approach
            if progress < 0.5:
                return BlockFocus.BASE
            else:
                return BlockFocus.BUILD

        # Default: base focus
        return BlockFocus.BASE

    def determine_progression(
        self, experience_level: ExperienceLevel, block_focus: BlockFocus
    ) -> str:
        """
        Determine progression strategy based on experience and focus.

        Args:
            experience_level: Athlete experience level
            block_focus: Training block focus

        Returns:
            Progression type string ("linear", "step", "exponential")
        """
        # Beginners: use linear progression (safer, more predictable)
        if experience_level == ExperienceLevel.BEGINNER:
            return "linear"

        # Intermediate: linear or step progression
        elif experience_level == ExperienceLevel.INTERMEDIATE:
            # Step progression for build/peak blocks
            if block_focus in [BlockFocus.BUILD, BlockFocus.PEAK]:
                return "step"
            return "linear"

        # Advanced/Elite: can handle more aggressive progression
        elif experience_level in [ExperienceLevel.ADVANCED, ExperienceLevel.ELITE]:
            # Exponential for peak blocks, step for build, linear for base
            if block_focus == BlockFocus.PEAK:
                return "exponential"
            elif block_focus == BlockFocus.BUILD:
                return "step"
            else:
                return "linear"

        # Default: linear
        return "linear"

    def calculate_load_ramp_rate(
        self, experience_level: ExperienceLevel, block_focus: BlockFocus
    ) -> float:
        """
        Calculate load ramp rate based on experience and focus.

        Args:
            experience_level: Athlete experience level
            block_focus: Training block focus

        Returns:
            Load ramp rate as decimal (e.g., 0.05 = 5% per week)
        """
        # Base ramp rates by experience level
        if experience_level == ExperienceLevel.BEGINNER:
            base_rate = 0.03  # 3% per week (conservative)
        elif experience_level == ExperienceLevel.INTERMEDIATE:
            base_rate = 0.05  # 5% per week (moderate)
        elif experience_level == ExperienceLevel.ADVANCED:
            base_rate = 0.08  # 8% per week (aggressive)
        elif experience_level == ExperienceLevel.ELITE:
            base_rate = 0.10  # 10% per week (very aggressive)
        else:
            base_rate = 0.05  # Default

        # Adjust based on block focus
        if block_focus == BlockFocus.BASE:
            # Base blocks: moderate ramp (volume focus)
            multiplier = 1.0
        elif block_focus == BlockFocus.BUILD:
            # Build blocks: higher ramp (intensity + volume)
            multiplier = 1.2
        elif block_focus == BlockFocus.PEAK:
            # Peak blocks: lower volume ramp, higher intensity
            multiplier = 0.8
        elif block_focus == BlockFocus.RECOVERY:
            # Recovery: negative ramp (decrease)
            multiplier = -1.0
        else:
            # Maintenance: minimal ramp
            multiplier = 0.5

        return base_rate * multiplier

    def _suggest_block_duration(
        self, block_focus: BlockFocus, experience_level: ExperienceLevel
    ) -> int:
        """
        Suggest block duration based on focus and experience.

        Args:
            block_focus: Training block focus
            experience_level: Athlete experience level

        Returns:
            Suggested duration in weeks (3-6)
        """
        # Base blocks: longer for beginners, shorter for advanced
        if block_focus == BlockFocus.BASE:
            if experience_level in [ExperienceLevel.BEGINNER, ExperienceLevel.INTERMEDIATE]:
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
