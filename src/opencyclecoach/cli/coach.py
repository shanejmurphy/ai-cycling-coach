"""Main CLI orchestrator for the training coach."""

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, Optional

import click

from opencyclecoach.builders import get_default_registry
from opencyclecoach.engines import BlockPlanner, ConstraintEngine, StrategyEngine
from opencyclecoach.exporters import CalendarExporter, ZwiftExporter
from opencyclecoach.models import (
    PlannedSession,
    State,
    TrainingBlock,
    TrainingWeek,
    UserProfile,
    Workout,
)
from opencyclecoach.storage import StateManager


def _get_enum_value(enum_or_str):
    """Get the value from an enum or return the string if it's already a string."""
    if isinstance(enum_or_str, str):
        return enum_or_str
    return enum_or_str.value


def load_profile(profile_name: str, data_dir: Path) -> UserProfile:
    """Load user profile from JSON file.

    Args:
        profile_name: Name of profile file (without .json extension)
        data_dir: Path to data directory

    Returns:
        UserProfile object

    Raises:
        FileNotFoundError: If profile file doesn't exist
        ValueError: If profile file is invalid
    """
    profiles_dir = data_dir / "profiles"
    profiles_dir.mkdir(parents=True, exist_ok=True)

    profile_file = profiles_dir / f"{profile_name}.json"

    if not profile_file.exists():
        raise FileNotFoundError(
            f"Profile file not found: {profile_file}\n"
            f"Please create a profile JSON file in {profiles_dir}"
        )

    try:
        with open(profile_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return UserProfile.model_validate(data)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in profile file {profile_file}: {e}") from e
    except Exception as e:
        raise ValueError(f"Failed to load profile from {profile_file}: {e}") from e


def get_data_dir() -> Path:
    """Get the data directory path.

    Returns:
        Path to data directory (defaults to 'data' in project root)
    """
    # Find project root by looking for pyproject.toml
    current = Path(__file__).resolve()
    while current.parent != current:
        if (current / "pyproject.toml").exists():
            return current / "data"
        current = current.parent

    # Fallback to 'data' in current directory
    return Path("data")


def check_block_expired(state: State, current_block: Optional[TrainingBlock]) -> bool:
    """Check if the current training block has expired.

    Args:
        state: Current state
        current_block: Current training block (if available)

    Returns:
        True if block expired or doesn't exist, False otherwise
    """
    if not state.current_block_id or not current_block:
        return True

    if not state.current_block_start_date:
        return True

    # Calculate block end date
    block_end_date = state.current_block_start_date + timedelta(
        weeks=current_block.duration_weeks
    )

    # Check if we've passed the end date or completed all weeks
    today = date.today()
    if today >= block_end_date:
        return True

    # Check if we've completed all weeks in the block
    if state.current_week_index >= current_block.duration_weeks:
        return True

    return False


def load_current_block(state: State, data_dir: Path) -> Optional[TrainingBlock]:
    """Load the current training block from state.

    Args:
        state: Current state
        data_dir: Path to data directory

    Returns:
        TrainingBlock if found, None otherwise
    """
    if not state.current_block_id:
        return None

    # Try to load block from blocks directory
    blocks_dir = data_dir / "blocks"
    blocks_dir.mkdir(parents=True, exist_ok=True)

    block_file = blocks_dir / f"{state.current_block_id}.json"

    if not block_file.exists():
        return None

    try:
        with open(block_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return TrainingBlock.model_validate(data)
    except Exception:
        return None


def save_block(block: TrainingBlock, data_dir: Path) -> None:
    """Save a training block to JSON file.

    Args:
        block: Training block to save
        data_dir: Path to data directory
    """
    blocks_dir = data_dir / "blocks"
    blocks_dir.mkdir(parents=True, exist_ok=True)

    block_file = blocks_dir / f"{block.block_id}.json"

    with open(block_file, "w", encoding="utf-8") as f:
        json.dump(block.model_dump(mode="json"), f, indent=2, default=str)


def generate_workouts_for_block(
    block: TrainingBlock, profile: UserProfile, registry
) -> Dict[str, Workout]:
    """Generate workouts for all sessions in a block.

    Args:
        block: Training block
        profile: User profile
        registry: Workout builder registry

    Returns:
        Dictionary mapping session identifiers to Workout objects
    """
    workouts: Dict[str, Workout] = {}

    for week in block.weeks:
        for session in week.sessions:
            # Generate workout ID if not present
            if not session.workout_id:
                # Use a simple identifier: block_id_week_session
                session_id = f"{block.block_id}_w{week.week_index}_d{session.day_of_week}"
            else:
                session_id = session.workout_id

            # Skip if workout already generated
            if session_id in workouts:
                continue

            # Build workout using registry
            try:
                workout = registry.build(
                    intent=session.intent,
                    duration_minutes=session.duration_minutes,
                    athlete=profile.athlete,
                    week_index=week.week_index,
                )
                workouts[session_id] = workout
            except ValueError as e:
                click.echo(
                    f"Warning: Could not build workout for {_get_enum_value(session.intent)}: {e}",
                    err=True,
                )

    return workouts


@click.command()
@click.option(
    "--profile",
    type=str,
    required=True,
    help="Profile name to load from data/profiles/ (without .json extension)",
)
@click.option(
    "--data-dir",
    type=click.Path(path_type=Path),
    default=None,
    help="Path to data directory (defaults to 'data' in project root)",
)
@click.option(
    "--zwift-path",
    type=click.Path(path_type=Path),
    default=None,
    help="Path to Zwift workout directory (defaults to Zwift's default directory)",
)
@click.option(
    "--output-dir",
    type=click.Path(path_type=Path),
    default=None,
    help="Path to output directory for calendar files (defaults to 'output/calendar')",
)
@click.option(
    "--force-regenerate",
    is_flag=True,
    help="Force regeneration of training block even if current block is still valid",
)
def main(
    profile: str,
    data_dir: Optional[Path],
    zwift_path: Optional[Path],
    output_dir: Optional[Path],
    force_regenerate: bool,
) -> None:
    """OpenCycleCoach - AI-powered cycling training plan generator.

    This CLI orchestrates the entire training plan generation process:
    1. Loads user profile and state
    2. Checks for FTP test requirements
    3. Generates or updates training blocks
    4. Builds workouts for all sessions
    5. Exports to Zwift and calendar formats
    6. Saves updated state
    """
    try:
        # Determine data directory
        if data_dir is None:
            data_dir = get_data_dir()

        click.echo(f"Using data directory: {data_dir}")

        # Load profile
        click.echo(f"Loading profile: {profile}...")
        user_profile = load_profile(profile, data_dir)
        click.echo(f"✓ Loaded profile for user: {user_profile.user_id}")

        # Load state
        click.echo("Loading state...")
        state_manager = StateManager(str(data_dir))
        state = state_manager.load()
        click.echo("✓ Loaded state")

        # Check if awaiting FTP test
        if state.awaiting_ftp_test:
            click.echo("\n⚠️  FTP Test Required")
            click.echo("You are scheduled for an FTP test.")
            new_ftp = click.prompt(
                "Enter your new FTP (watts)", type=int, default=user_profile.athlete.ftp
            )

            # Update FTP in profile
            user_profile.athlete.ftp = new_ftp
            state.awaiting_ftp_test = False
            state.last_ftp_update = datetime.now()

            # Save updated profile
            profiles_dir = data_dir / "profiles"
            profile_file = profiles_dir / f"{profile}.json"
            with open(profile_file, "w", encoding="utf-8") as f:
                json.dump(user_profile.model_dump(mode="json"), f, indent=2, default=str)

            click.echo(f"✓ Updated FTP to {new_ftp}W")

        # Load current block
        current_block = load_current_block(state, data_dir)

        # Check if we need a new block
        need_new_block = force_regenerate or check_block_expired(state, current_block)

        if need_new_block:
            click.echo("\n📅 Generating new training block...")

            # Generate strategy
            strategy_engine = StrategyEngine()
            current_week_in_plan = (
                state.current_week_index if state.current_block_id else 0
            )
            strategy = strategy_engine.generate_strategy(
                profile=user_profile,
                current_week_in_plan=current_week_in_plan,
            )

            click.echo(
                f"  Focus: {_get_enum_value(strategy.block_focus)}, "
                f"Duration: {strategy.duration_weeks} weeks, "
                f"Progression: {strategy.progression_type}"
            )

            # Generate block
            block_planner = BlockPlanner()
            start_date = date.today()
            if state.current_block_start_date and current_block:
                # Start new block the Monday after current block ends
                last_block_end = state.current_block_start_date + timedelta(
                    weeks=current_block.duration_weeks
                )
                # Get next Monday
                days_until_monday = (7 - last_block_end.weekday()) % 7
                if days_until_monday == 0:
                    days_until_monday = 7
                start_date = last_block_end + timedelta(days=days_until_monday)
            elif state.current_block_start_date:
                # Block file missing but we have a start date - use today or next Monday
                days_until_monday = (7 - date.today().weekday()) % 7
                if days_until_monday == 0:
                    days_until_monday = 7
                start_date = date.today() + timedelta(days=days_until_monday)

            new_block = block_planner.plan_block(
                profile=user_profile,
                block_focus=strategy.block_focus,
                start_date=start_date,
                duration_weeks=strategy.duration_weeks,
                progression_type=strategy.progression_type,
                include_deload=strategy.include_deload,
                base_hours_per_week=strategy.base_hours_per_week,
            )

            # Validate block
            constraint_engine = ConstraintEngine(user_profile.preferences)
            all_violations = []
            for week in new_block.weeks:
                violations = constraint_engine.validate_week(week, user_profile)
                all_violations.extend(violations)

            errors = [v for v in all_violations if v.severity == "error"]
            if errors:
                click.echo("\n⚠️  Constraint violations found:", err=True)
                for violation in errors:
                    click.echo(f"  ❌ {violation.message}", err=True)
                click.echo(
                    "\nWarning: Block generated with constraint violations. "
                    "Please review the plan.",
                    err=True,
                )
            else:
                warnings = [v for v in all_violations if v.severity == "warning"]
                if warnings:
                    click.echo("\n⚠️  Warnings:", err=True)
                    for violation in warnings:
                        click.echo(f"  ⚠️  {violation.message}", err=True)

            # Save block
            save_block(new_block, data_dir)
            click.echo(f"✓ Generated block: {new_block.block_id}")

            # Update state
            state.current_block_id = new_block.block_id
            state.current_week_index = 0
            state.current_block_start_date = new_block.start_date
            state.last_plan_generation = datetime.now()

            current_block = new_block
        else:
            click.echo(f"\n✓ Using existing block: {state.current_block_id}")

        # Generate workouts for current week
        if not current_block:
            click.echo("Error: No training block available", err=True)
            sys.exit(1)

        current_week = None
        if state.current_week_index < len(current_block.weeks):
            current_week = current_block.weeks[state.current_week_index]
        else:
            # Use last week if we've exceeded
            current_week = current_block.weeks[-1]

        click.echo(f"\n🏋️  Generating workouts for week {state.current_week_index + 1}...")

        # Generate all workouts for the block (for export)
        registry = get_default_registry()
        workouts = generate_workouts_for_block(current_block, user_profile, registry)
        click.echo(f"✓ Generated {len(workouts)} workouts")

        # Export to Zwift
        click.echo("\n📤 Exporting to Zwift...")
        zwift_exporter = ZwiftExporter(
            zwift_path=str(zwift_path) if zwift_path else None,
            user_id=user_profile.user_id,
        )

        zwift_count = 0
        for week in current_block.weeks:
            for session in week.sessions:
                session_id = (
                    session.workout_id
                    or f"{current_block.block_id}_w{week.week_index}_d{session.day_of_week}"
                )
                if session_id in workouts:
                    workout = workouts[session_id]
                    try:
                        zwift_exporter.export_session(
                            session=session,
                            workout=workout,
                            athlete=user_profile.athlete,
                        )
                        zwift_count += 1
                    except Exception as e:
                        click.echo(
                            f"  Warning: Failed to export {_get_enum_value(session.intent)} to Zwift: {e}",
                            err=True,
                        )

        click.echo(f"✓ Exported {zwift_count} workouts to Zwift")

        # Export to Calendar
        click.echo("\n📅 Exporting to Calendar...")
        calendar_exporter = CalendarExporter(output_dir=output_dir)

        # Export current week
        week_sessions = current_week.sessions
        week_workouts = {}
        for session in week_sessions:
            session_id = (
                session.workout_id
                or f"{current_block.block_id}_w{current_week.week_index}_d{session.day_of_week}"
            )
            if session_id in workouts:
                week_workouts[session_id] = workouts[session_id]

        try:
            calendar_path = calendar_exporter.export_week(
                sessions=week_sessions,
                athlete=user_profile.athlete,
                workouts=week_workouts,
                calendar_name=f"Training Plan - {user_profile.user_id}",
                filename=f"week_{state.current_week_index + 1}.ics",
            )
            click.echo(f"✓ Exported calendar to {calendar_path}")
        except Exception as e:
            click.echo(f"  Warning: Failed to export calendar: {e}", err=True)

        # Save updated state
        click.echo("\n💾 Saving state...")
        state_manager.save(state)
        click.echo("✓ State saved")

        click.echo("\n✅ Training plan generation complete!")
        click.echo(f"\nCurrent block: {state.current_block_id}")
        click.echo(f"Current week: {state.current_week_index + 1} of {current_block.duration_weeks}")
        if current_week.start_date:
            click.echo(f"Week start: {current_week.start_date}")

    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except KeyboardInterrupt:
        click.echo("\n\nInterrupted by user", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
