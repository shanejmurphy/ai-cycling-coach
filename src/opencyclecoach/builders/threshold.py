"""Threshold workout builder (e.g., 2x20min @ FTP)."""

from typing import Optional

from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete
from opencyclecoach.models.workout import StepType, Workout, WorkoutStep


def build_threshold_workout(
    intent: SessionIntent,
    duration_minutes: int,
    athlete: Athlete,
    week_index: Optional[int] = None,
) -> Workout:
    """
    Build a threshold workout (sweet spot to FTP).

    Typical structure:
    - Warmup: 10-15 min @ 50-60% FTP
    - Intervals: 2-4x intervals @ 90-105% FTP with recovery
    - Cooldown: 5-10 min @ 50-60% FTP

    Progression: As weeks progress, increase interval duration or number of intervals.

    Args:
        intent: Session intent (should be THRESHOLD)
        duration_minutes: Target total duration in minutes
        athlete: Athlete profile with FTP
        week_index: Week index for progression (0-based, None = week 0)

    Returns:
        A Workout with threshold intervals
    """
    week_idx = week_index if week_index is not None else 0
    ftp = athlete.ftp

    # Calculate available time for intervals (subtract warmup and cooldown)
    warmup_minutes = 10
    cooldown_minutes = 5
    available_minutes = max(20, duration_minutes - warmup_minutes - cooldown_minutes)

    # Progression: increase intensity and/or duration as weeks progress
    # Week 0-1: Sweet spot (90-95% FTP)
    # Week 2-3: Threshold (95-100% FTP)
    # Week 4+: FTP+ (100-105% FTP)
    if week_idx <= 1:
        target_percent = 92.5  # Sweet spot
        interval_duration_min = 15
        recovery_duration_min = 3
    elif week_idx <= 3:
        target_percent = 98.0  # Threshold
        interval_duration_min = 20
        recovery_duration_min = 4
    else:
        target_percent = 102.5  # FTP+
        interval_duration_min = 20
        recovery_duration_min = 5

    # Calculate number of intervals that fit
    # Each interval set = interval + recovery (except last one)
    interval_set_duration = interval_duration_min + recovery_duration_min
    num_intervals = max(2, int(available_minutes / interval_set_duration))
    
    # Adjust if we have extra time - add to last recovery or increase interval duration
    total_interval_time = (num_intervals * interval_duration_min) + (
        (num_intervals - 1) * recovery_duration_min
    )
    if total_interval_time < available_minutes - 5:
        # Add extra time to intervals
        extra_time = available_minutes - total_interval_time - 5
        interval_duration_min += extra_time // num_intervals

    steps: list[WorkoutStep] = []

    # Warmup
    steps.append(
        WorkoutStep(
            step_type=StepType.WARMUP,
            duration_seconds=warmup_minutes * 60,
            power_target_percent_ftp=55.0,
            cadence_target=90,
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
                cadence_target=90,
                description=f"Threshold interval {i+1}/{num_intervals}",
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
        name=f"Threshold Intervals ({num_intervals}x{interval_duration_min}min)",
        description=f"Threshold workout: {num_intervals} intervals @ {target_percent:.0f}% FTP",
        steps=steps,
        total_duration_seconds=total_duration,
    )
