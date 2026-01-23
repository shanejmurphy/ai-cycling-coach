"""VO2 max workout builder (e.g., 5x3min @ 120% FTP)."""

from typing import Optional

from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete
from opencyclecoach.models.workout import StepType, Workout, WorkoutStep


def build_vo2_workout(
    intent: SessionIntent,
    duration_minutes: int,
    athlete: Athlete,
    week_index: Optional[int] = None,
) -> Workout:
    """
    Build a VO2 max interval workout.

    Typical structure:
    - Warmup: 10-15 min @ 50-60% FTP
    - Intervals: 3-8x intervals @ 110-130% FTP with recovery
    - Cooldown: 5-10 min @ 50-60% FTP

    Progression: As weeks progress, increase number of intervals or duration.

    Args:
        intent: Session intent (should be VO2_MAX)
        duration_minutes: Target total duration in minutes
        athlete: Athlete profile with FTP
        week_index: Week index for progression (0-based, None = week 0)

    Returns:
        A Workout with VO2 max intervals
    """
    week_idx = week_index if week_index is not None else 0
    ftp = athlete.ftp

    # Calculate available time for intervals
    warmup_minutes = 15
    cooldown_minutes = 5
    available_minutes = max(30, duration_minutes - warmup_minutes - cooldown_minutes)

    # Progression: increase number of intervals or duration
    # Week 0-1: 3-4 intervals @ 110-115% FTP, 3min intervals
    # Week 2-3: 4-5 intervals @ 115-120% FTP, 3-4min intervals
    # Week 4+: 5-6 intervals @ 120-125% FTP, 3-4min intervals
    if week_idx <= 1:
        target_percent = 112.5
        interval_duration_min = 3
        recovery_duration_min = 3
        base_num_intervals = 3
    elif week_idx <= 3:
        target_percent = 117.5
        interval_duration_min = 3
        recovery_duration_min = 3
        base_num_intervals = 4
    else:
        target_percent = 122.5
        interval_duration_min = 4
        recovery_duration_min = 4
        base_num_intervals = 5

    # Calculate number of intervals that fit
    interval_set_duration = interval_duration_min + recovery_duration_min
    max_intervals = int(available_minutes / interval_set_duration)
    # Use base_num_intervals as minimum, but allow more if time permits
    num_intervals = max(base_num_intervals, max_intervals)
    num_intervals = max(3, num_intervals)  # Minimum 3 intervals

    steps: list[WorkoutStep] = []

    # Warmup
    steps.append(
        WorkoutStep(
            step_type=StepType.WARMUP,
            duration_seconds=warmup_minutes * 60,
            power_target_percent_ftp=55.0,
            cadence_target=95,
            description="Easy warmup",
        )
    )

    # Intervals with recovery
    for i in range(num_intervals):
        # Interval
        steps.append(
            WorkoutStep(
                step_type=StepType.INTERVAL,
                duration_seconds=interval_duration_min * 60,
                power_target_percent_ftp=target_percent,
                cadence_target=95,
                description=f"VO2 max interval {i+1}/{num_intervals}",
            )
        )

        # Recovery (except after last interval)
        if i < num_intervals - 1:
            steps.append(
                WorkoutStep(
                    step_type=StepType.RECOVERY,
                    duration_seconds=recovery_duration_min * 60,
                    power_target_percent_ftp=50.0,
                    cadence_target=90,
                    description="Active recovery",
                )
            )

    # Cooldown
    steps.append(
        WorkoutStep(
            step_type=StepType.COOLDOWN,
            duration_seconds=cooldown_minutes * 60,
            power_target_percent_ftp=55.0,
            cadence_target=90,
            description="Easy cooldown",
        )
    )

    total_duration = sum(step.duration_seconds for step in steps)

    return Workout(
        name=f"VO2 Max Intervals ({num_intervals}x{interval_duration_min}min)",
        description=f"VO2 max workout: {num_intervals} intervals @ {target_percent:.0f}% FTP",
        steps=steps,
        total_duration_seconds=total_duration,
    )
