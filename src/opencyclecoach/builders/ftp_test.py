"""FTP test workout builder (ramp test protocol)."""

from typing import Optional

from opencyclecoach.models.plan import SessionIntent
from opencyclecoach.models.profile import Athlete
from opencyclecoach.models.workout import StepType, Workout, WorkoutStep


def build_ftp_test_workout(
    intent: SessionIntent,
    duration_minutes: int,
    athlete: Athlete,
    week_index: Optional[int] = None,
) -> Workout:
    """
    Build an FTP ramp test workout.

    Standard ramp test protocol:
    - Warmup: 10 min @ 50% FTP
    - Ramp: Start at 50% FTP, increase by 5% every minute until failure
    - Cooldown: 10 min @ 50% FTP

    The test typically lasts 20-30 minutes total, with the ramp portion
    being 10-20 minutes depending on fitness level.

    Args:
        intent: Session intent (should be FTP_TEST)
        duration_minutes: Target duration (typically 20-30 min for ramp test)
        athlete: Athlete profile with current FTP estimate
        week_index: Week index (not used for FTP test)

    Returns:
        A Workout with ramp test protocol
    """
    ftp = athlete.ftp

    # Standard ramp test structure
    warmup_minutes = 10
    cooldown_minutes = 10
    
    # Ramp test: start at 50% FTP, increase 5% per minute
    # Typical ramp duration: 10-20 minutes (until failure)
    # We'll create a 20-minute ramp, but user should stop when they can't continue
    ramp_duration_minutes = min(20, duration_minutes - warmup_minutes - cooldown_minutes)
    ramp_duration_minutes = max(10, ramp_duration_minutes)  # Minimum 10 min ramp

    steps: list[WorkoutStep] = []

    # Warmup
    steps.append(
        WorkoutStep(
            step_type=StepType.WARMUP,
            duration_seconds=warmup_minutes * 60,
            power_target_percent_ftp=50.0,
            cadence_target=90,
            description="Easy warmup - prepare for test",
        )
    )

    # Ramp: Create 1-minute steps increasing by 5% FTP each minute
    # Start at 50% FTP, go up to ~150% FTP (20 minutes)
    start_percent = 50.0
    increment_percent = 5.0
    
    for minute in range(ramp_duration_minutes):
        current_percent = start_percent + (minute * increment_percent)
        steps.append(
            WorkoutStep(
                step_type=StepType.INTERVAL,
                duration_seconds=60,  # 1 minute per step
                power_target_percent_ftp=current_percent,
                cadence_target=90,
                description=f"Ramp: {current_percent:.0f}% FTP (minute {minute + 1})",
            )
        )

    # Cooldown
    steps.append(
        WorkoutStep(
            step_type=StepType.COOLDOWN,
            duration_seconds=cooldown_minutes * 60,
            power_target_percent_ftp=50.0,
            cadence_target=90,
            description="Easy cooldown - test complete",
        )
    )

    total_duration = sum(step.duration_seconds for step in steps)

    return Workout(
        name="FTP Ramp Test",
        description=(
            f"Ramp test: Start at 50% FTP, increase 5% per minute. "
            f"Stop when you can no longer maintain the power target. "
            f"Your FTP will be calculated as 75% of the highest 1-minute power you completed."
        ),
        steps=steps,
        total_duration_seconds=total_duration,
    )
