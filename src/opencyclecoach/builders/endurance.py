"""Endurance workout builder (Zone 2 rides)."""

from typing import Optional

from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete
from opencyclecoach.models.workout import StepType, Workout, WorkoutStep


def build_endurance_workout(
    intent: SessionIntent,
    duration_minutes: int,
    athlete: Athlete,
    week_index: Optional[int] = None,
) -> Workout:
    """
    Build an endurance/Zone 2 workout.

    Typical structure:
    - Warmup: 5-10 min @ 50-60% FTP
    - Main: Steady Zone 2 (55-75% FTP)
    - Cooldown: 5-10 min @ 50-60% FTP

    Progression: Generally consistent, but can add slight variations for longer rides.

    Args:
        intent: Session intent (should be ENDURANCE)
        duration_minutes: Target total duration in minutes
        athlete: Athlete profile with FTP
        week_index: Week index for progression (0-based, None = week 0)

    Returns:
        A Workout with Zone 2 endurance riding
    """
    week_idx = week_index if week_index is not None else 0
    ftp = athlete.ftp

    # For shorter rides, use shorter warmup/cooldown
    if duration_minutes <= 60:
        warmup_minutes = 5
        cooldown_minutes = 5
    else:
        warmup_minutes = 10
        cooldown_minutes = 10

    # Calculate main endurance duration
    main_duration_minutes = duration_minutes - warmup_minutes - cooldown_minutes
    main_duration_minutes = max(20, main_duration_minutes)  # Minimum 20 min main

    # Zone 2 is typically 55-75% FTP, we'll target 65% for steady endurance
    # For longer rides (>2 hours), can add some variation
    target_percent = 65.0
    if main_duration_minutes > 120 and week_idx > 2:
        # Add slight variation for longer rides to prevent monotony
        # Use steady state but note it can vary slightly
        target_percent = 65.0

    steps: list[WorkoutStep] = []

    # Warmup
    steps.append(
        WorkoutStep(
            step_type=StepType.WARMUP,
            duration_seconds=warmup_minutes * 60,
            power_target_percent_ftp=55.0,
            cadence_target=85,
            description="Easy warmup",
        )
    )

    # Main endurance block
    steps.append(
        WorkoutStep(
            step_type=StepType.STEADY,
            duration_seconds=main_duration_minutes * 60,
            power_target_percent_ftp=target_percent,
            cadence_target=85,
            description=f"Zone 2 endurance ({main_duration_minutes} min)",
        )
    )

    # Cooldown
    steps.append(
        WorkoutStep(
            step_type=StepType.COOLDOWN,
            duration_seconds=cooldown_minutes * 60,
            power_target_percent_ftp=55.0,
            cadence_target=85,
            description="Easy cooldown",
        )
    )

    total_duration = sum(step.duration_seconds for step in steps)

    return Workout(
        name=f"Zone 2 Endurance ({duration_minutes} min)",
        description=f"Endurance ride: Zone 2 @ {target_percent:.0f}% FTP",
        steps=steps,
        total_duration_seconds=total_duration,
    )
