"""Integration tests for full training plan generation flow."""

import json
import tempfile
from datetime import date
from pathlib import Path

import pytest

from opencyclecoach.builders import get_default_registry
from opencyclecoach.engines import BlockPlanner, ConstraintEngine, StrategyEngine
from opencyclecoach.exporters import CalendarExporter, ZwiftExporter
from opencyclecoach.models.plan import BlockFocus, LoadCategory
from opencyclecoach.models.profile import (
    Athlete,
    Availability,
    ExperienceLevel,
    Goal,
    GoalType,
    Preferences,
    UserProfile,
)
from opencyclecoach.storage import StateManager
from opencyclecoach.models.state import State


@pytest.fixture
def sample_profile():
    """Create a sample user profile."""
    return UserProfile(
        user_id="test_user",
        athlete=Athlete(ftp=250, weight_kg=70.0, experience_level=ExperienceLevel.INTERMEDIATE),
        goal=Goal(type=GoalType.FTP_IMPROVEMENT, time_horizon_weeks=12),
        availability=Availability(
            days_per_week=5,
            hours_per_week=10.0,
            available_days=[0, 1, 2, 3, 4],  # Mon-Fri
            preferred_long_ride_day=None,
        ),
        preferences=Preferences(
            max_hard_sessions_per_week=2,
            min_rest_days_between_hard=1,
            no_intensity_days=[],
            preferred_hard_days=[1, 3],  # Tuesday, Thursday
        ),
    )


class TestFullFlow:
    """Integration tests for complete training plan generation flow."""

    def test_full_plan_generation_flow(self, sample_profile):
        """Test complete flow: strategy -> block -> workouts -> export."""
        # Step 1: Generate strategy
        strategy_engine = StrategyEngine()
        strategy = strategy_engine.generate_strategy(
            profile=sample_profile,
            current_week_in_plan=0,
        )

        assert strategy.block_focus in BlockFocus
        assert strategy.duration_weeks is not None
        assert strategy.progression_type in ["linear", "step", "exponential"]

        # Step 2: Generate training block
        block_planner = BlockPlanner()
        start_date = date(2024, 1, 1)
        block = block_planner.plan_block(
            profile=sample_profile,
            block_focus=strategy.block_focus,
            start_date=start_date,
            duration_weeks=strategy.duration_weeks,
            progression_type=strategy.progression_type,
            include_deload=strategy.include_deload,
            base_hours_per_week=strategy.base_hours_per_week,
        )

        assert block.block_id is not None
        assert len(block.weeks) == strategy.duration_weeks
        assert all(len(week.sessions) > 0 for week in block.weeks)

        # Step 3: Validate block constraints
        constraint_engine = ConstraintEngine(sample_profile.preferences)
        all_violations = []
        for week in block.weeks:
            violations = constraint_engine.validate_week(week, sample_profile)
            all_violations.extend(violations)

        errors = [v for v in all_violations if v.severity == "error"]
        assert len(errors) == 0, f"Constraint violations: {[v.message for v in errors]}"

        # Step 4: Generate workouts
        registry = get_default_registry()
        workouts = {}
        for week in block.weeks:
            for session in week.sessions:
                workout = registry.build(
                    intent=session.intent,
                    duration_minutes=session.duration_minutes,
                    athlete=sample_profile.athlete,
                    week_index=week.week_index,
                )
                session_id = f"{block.block_id}_w{week.week_index}_d{session.day_of_week}"
                workouts[session_id] = workout

        assert len(workouts) > 0
        assert all(workout.validate_duration() for workout in workouts.values())

        # Step 5: Export to Zwift
        with tempfile.TemporaryDirectory() as tmpdir:
            zwift_exporter = ZwiftExporter(
                zwift_path=tmpdir,
                user_id=sample_profile.user_id,
                auto_copy_to_zwift=False,
            )

            zwift_files = []
            for week in block.weeks:
                for session in week.sessions:
                    session_id = f"{block.block_id}_w{week.week_index}_d{session.day_of_week}"
                    if session_id in workouts:
                        file_path = zwift_exporter.export_session(
                            session=session,
                            workout=workouts[session_id],
                            athlete=sample_profile.athlete,
                        )
                        zwift_files.append(file_path)

            assert len(zwift_files) > 0
            assert all(f.exists() for f in zwift_files)

        # Step 6: Export to Calendar
        with tempfile.TemporaryDirectory() as tmpdir:
            calendar_exporter = CalendarExporter(output_dir=Path(tmpdir))

            for week in block.weeks:
                week_workouts = {}
                for session in week.sessions:
                    session_id = f"{block.block_id}_w{week.week_index}_d{session.day_of_week}"
                    if session_id in workouts:
                        week_workouts[session_id] = workouts[session_id]

                calendar_file = calendar_exporter.export_week(
                    sessions=week.sessions,
                    athlete=sample_profile.athlete,
                    workouts=week_workouts,
                    filename=f"week_{week.week_index + 1}.ics",
                )
                assert calendar_file.exists()

    def test_state_persistence_flow(self, sample_profile):
        """Test flow with state persistence."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Step 1: Initialize state manager
            state_manager = StateManager(data_dir=tmpdir)
            state = state_manager.load()
            assert state.current_block_id is None

            # Step 2: Generate and save block
            strategy_engine = StrategyEngine()
            strategy = strategy_engine.generate_strategy(sample_profile)

            block_planner = BlockPlanner()
            block = block_planner.plan_block(
                profile=sample_profile,
                block_focus=strategy.block_focus,
                duration_weeks=strategy.duration_weeks,
            )

            # Update state
            state.current_block_id = block.block_id
            state.current_week_index = 0
            state.current_block_start_date = block.start_date
            state_manager.save(state)

            # Step 3: Load state and verify
            loaded_state = state_manager.load()
            assert loaded_state.current_block_id == block.block_id
            assert loaded_state.current_week_index == 0

    def test_multiple_blocks_progression(self, sample_profile):
        """Test generating multiple blocks with progression."""
        strategy_engine = StrategyEngine()
        block_planner = BlockPlanner()

        blocks = []
        current_week = 0

        # Generate 3 blocks
        for i in range(3):
            strategy = strategy_engine.generate_strategy(
                profile=sample_profile,
                current_week_in_plan=current_week,
            )

            start_date = date(2024, 1, 1) if i == 0 else blocks[-1].start_date
            block = block_planner.plan_block(
                profile=sample_profile,
                block_focus=strategy.block_focus,
                start_date=start_date,
                duration_weeks=strategy.duration_weeks,
            )

            blocks.append(block)
            current_week += block.duration_weeks

        # Verify progression
        assert len(blocks) == 3
        assert all(block.block_id is not None for block in blocks)

        # Verify focus progression (should move from base -> build -> peak)
        focus_sequence = [block.focus for block in blocks]
        # Early blocks should be base, later blocks should be build/peak
        assert focus_sequence[0] in [BlockFocus.BASE, BlockFocus.BUILD]

    def test_workout_generation_for_all_sessions(self, sample_profile):
        """Test that workouts can be generated for all session types."""
        block_planner = BlockPlanner()
        block = block_planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BUILD,
            duration_weeks=4,
        )

        registry = get_default_registry()
        all_workouts_generated = True
        failed_sessions = []

        for week in block.weeks:
            for session in week.sessions:
                try:
                    workout = registry.build(
                        intent=session.intent,
                        duration_minutes=session.duration_minutes,
                        athlete=sample_profile.athlete,
                        week_index=week.week_index,
                    )
                    assert workout is not None
                except (ValueError, KeyError) as e:
                    all_workouts_generated = False
                    failed_sessions.append((session.intent, str(e)))

        assert all_workouts_generated, f"Failed to generate workouts: {failed_sessions}"

    def test_constraint_satisfaction_across_weeks(self, sample_profile):
        """Test that all weeks in a block satisfy constraints."""
        block_planner = BlockPlanner()
        block = block_planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BUILD,
            duration_weeks=4,
        )

        constraint_engine = ConstraintEngine(sample_profile.preferences)

        for week in block.weeks:
            violations = constraint_engine.validate_week(week, sample_profile)
            errors = [v for v in violations if v.severity == "error"]
            assert len(errors) == 0, f"Week {week.week_index} violations: {[v.message for v in errors]}"

    def test_export_all_formats(self, sample_profile):
        """Test exporting to both Zwift and Calendar formats."""
        block_planner = BlockPlanner()
        block = block_planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BASE,
            duration_weeks=3,  # BASE blocks require at least 3 weeks
        )

        registry = get_default_registry()
        workouts = {}
        for week in block.weeks:
            for session in week.sessions:
                workout = registry.build(
                    intent=session.intent,
                    duration_minutes=session.duration_minutes,
                    athlete=sample_profile.athlete,
                    week_index=week.week_index,
                )
                session_id = f"{block.block_id}_w{week.week_index}_d{session.day_of_week}"
                workouts[session_id] = workout

        with tempfile.TemporaryDirectory() as tmpdir:
            # Export to Zwift
            zwift_dir = Path(tmpdir) / "zwift"
            zwift_exporter = ZwiftExporter(
                zwift_path=str(zwift_dir),
                user_id=sample_profile.user_id,
                auto_copy_to_zwift=False,
            )

            zwift_count = 0
            for week in block.weeks:
                for session in week.sessions:
                    session_id = f"{block.block_id}_w{week.week_index}_d{session.day_of_week}"
                    if session_id in workouts:
                        zwift_exporter.export_session(
                            session=session,
                            workout=workouts[session_id],
                            athlete=sample_profile.athlete,
                        )
                        zwift_count += 1

            # Export to Calendar
            calendar_dir = Path(tmpdir) / "calendar"
            calendar_exporter = CalendarExporter(output_dir=calendar_dir)

            for week in block.weeks:
                week_workouts = {}
                for session in week.sessions:
                    session_id = f"{block.block_id}_w{week.week_index}_d{session.day_of_week}"
                    if session_id in workouts:
                        week_workouts[session_id] = workouts[session_id]

                calendar_exporter.export_week(
                    sessions=week.sessions,
                    athlete=sample_profile.athlete,
                    workouts=week_workouts,
                )

            # Verify files were created
            zwift_files = list(zwift_dir.rglob("*.zwo"))
            calendar_files = list(calendar_dir.rglob("*.ics"))

            assert len(zwift_files) == zwift_count
            assert len(calendar_files) == len(block.weeks)

    def test_profile_serialization_roundtrip(self, sample_profile):
        """Test that profile can be serialized and deserialized."""
        with tempfile.TemporaryDirectory() as tmpdir:
            profiles_dir = Path(tmpdir) / "profiles"
            profiles_dir.mkdir()

            # Save profile
            profile_file = profiles_dir / "test_profile.json"
            with open(profile_file, "w") as f:
                json.dump(sample_profile.model_dump(mode="json"), f, indent=2, default=str)

            # Load profile
            with open(profile_file, "r") as f:
                data = json.load(f)
            loaded_profile = UserProfile.model_validate(data)

            # Verify
            assert loaded_profile.user_id == sample_profile.user_id
            assert loaded_profile.athlete.ftp == sample_profile.athlete.ftp
            assert loaded_profile.goal.type == sample_profile.goal.type

    def test_block_serialization_roundtrip(self, sample_profile):
        """Test that training block can be serialized and deserialized."""
        block_planner = BlockPlanner()
        block = block_planner.plan_block(
            profile=sample_profile,
            block_focus=BlockFocus.BUILD,
            duration_weeks=3,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            blocks_dir = Path(tmpdir) / "blocks"
            blocks_dir.mkdir()

            # Save block
            block_file = blocks_dir / f"{block.block_id}.json"
            with open(block_file, "w") as f:
                json.dump(block.model_dump(mode="json"), f, indent=2, default=str)

            # Load block
            with open(block_file, "r") as f:
                data = json.load(f)
            loaded_block = block.__class__.model_validate(data)

            # Verify
            assert loaded_block.block_id == block.block_id
            assert loaded_block.focus == block.focus
            assert len(loaded_block.weeks) == len(block.weeks)
