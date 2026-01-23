"""Tests for Zwift exporter."""

import os
import tempfile
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import pytest

from opencyclecoach.exporters.zwift import ZwiftExporter
from opencyclecoach.models.plan import LoadCategory, PlannedSession, SessionIntent
from opencyclecoach.models.profile import Athlete, ExperienceLevel
from opencyclecoach.models.workout import StepType, Workout, WorkoutStep


@pytest.fixture
def sample_athlete():
    """Create a sample athlete."""
    return Athlete(ftp=250, experience_level=ExperienceLevel.INTERMEDIATE)


@pytest.fixture
def sample_workout():
    """Create a sample workout."""
    return Workout(
        name="Test Workout",
        description="A test workout",
        steps=[
            WorkoutStep(
                step_type=StepType.WARMUP,
                duration_seconds=600,
                power_target_percent_ftp=55.0,
                cadence_target=90,
            ),
            WorkoutStep(
                step_type=StepType.INTERVAL,
                duration_seconds=1200,
                power_target_percent_ftp=90.0,
                cadence_target=90,
            ),
            WorkoutStep(
                step_type=StepType.COOLDOWN,
                duration_seconds=300,
                power_target_percent_ftp=55.0,
                cadence_target=90,
            ),
        ],
        total_duration_seconds=2100,
    )


@pytest.fixture
def sample_session():
    """Create a sample planned session."""
    return PlannedSession(
        day_of_week=0,
        date=date(2024, 1, 15),
        intent=SessionIntent.THRESHOLD,
        duration_minutes=60,
        load=LoadCategory.HIGH,
    )


class TestZwiftExporter:
    """Test suite for ZwiftExporter."""

    def test_exporter_creation(self):
        """Test exporter creation with custom path."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user")
            assert exporter.zwift_path == Path(tmpdir)
            assert exporter.user_id == "test_user"
            assert exporter.workout_dir.exists()

    def test_exporter_creation_default_path(self):
        """Test exporter creation with default path."""
        exporter = ZwiftExporter(user_id="test_user", auto_copy_to_zwift=False)
        # Should use default Zwift directory structure
        assert exporter.zwift_path is not None

    def test_export_workout(self, sample_workout, sample_session, sample_athlete):
        """Test exporting a workout to ZWO file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user", auto_copy_to_zwift=False)
            file_path = exporter.export_workout(
                workout=sample_workout,
                session=sample_session,
                athlete=sample_athlete,
            )

            assert file_path.exists()
            assert file_path.suffix == ".zwo"
            assert "threshold" in file_path.name.lower()
            assert "60min" in file_path.name

    def test_export_workout_filename_format(self, sample_workout, sample_session, sample_athlete):
        """Test that exported file has correct naming format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user", auto_copy_to_zwift=False)
            file_path = exporter.export_workout(
                workout=sample_workout,
                session=sample_session,
                athlete=sample_athlete,
            )

            # Format: YYYY-MM-DD_<sessionType>_<duration>min.zwo
            filename = file_path.name
            assert filename.startswith("2024-01-15_")
            assert filename.endswith("_60min.zwo")

    def test_export_workout_xml_structure(self, sample_workout, sample_session, sample_athlete):
        """Test that exported ZWO file has correct XML structure."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user", auto_copy_to_zwift=False)
            file_path = exporter.export_workout(
                workout=sample_workout,
                session=sample_session,
                athlete=sample_athlete,
            )

            # Parse XML
            tree = ET.parse(file_path)
            root = tree.getroot()

            assert root.tag == "workout_file"
            assert root.find("author") is not None
            assert root.find("name") is not None
            assert root.find("sportType") is not None
            assert root.find("workout") is not None

    def test_export_workout_contains_steps(self, sample_workout, sample_session, sample_athlete):
        """Test that exported workout contains workout steps."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user", auto_copy_to_zwift=False)
            file_path = exporter.export_workout(
                workout=sample_workout,
                session=sample_session,
                athlete=sample_athlete,
            )

            tree = ET.parse(file_path)
            root = tree.getroot()
            workout_elem = root.find("workout")

            # Should have workout blocks (Warmup, SteadyState, Cooldown, etc.)
            blocks = list(workout_elem)
            assert len(blocks) > 0

    def test_export_workout_power_conversion(self, sample_athlete):
        """Test that power is correctly converted to FTP percentage."""
        workout = Workout(
            name="Power Test",
            steps=[
                WorkoutStep(
                    step_type=StepType.INTERVAL,
                    duration_seconds=300,
                    power_target_percent_ftp=90.0,  # 90% of 250 = 225W
                )
            ],
            total_duration_seconds=300,
        )
        session = PlannedSession(
            day_of_week=0,
            date=date(2024, 1, 15),
            intent=SessionIntent.THRESHOLD,
            duration_minutes=5,
            load=LoadCategory.HIGH,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user", auto_copy_to_zwift=False)
            file_path = exporter.export_workout(
                workout=workout,
                session=session,
                athlete=sample_athlete,
            )

            tree = ET.parse(file_path)
            root = tree.getroot()
            workout_elem = root.find("workout")
            blocks = list(workout_elem)

            # Check that power is set correctly
            for block in blocks:
                power_attr = block.get("Power")
                if power_attr:
                    # Should be around 90% (allow some rounding)
                    power_percent = float(power_attr)
                    assert 85 <= power_percent <= 95

    def test_export_session_convenience_method(self, sample_workout, sample_session, sample_athlete):
        """Test export_session convenience method."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user", auto_copy_to_zwift=False)
            file_path = exporter.export_session(
                session=sample_session,
                workout=sample_workout,
                athlete=sample_athlete,
            )

            assert file_path.exists()
            assert file_path.suffix == ".zwo"

    def test_export_workout_without_date(self, sample_workout, sample_athlete):
        """Test exporting workout when session has no date."""
        session = PlannedSession(
            day_of_week=0,
            date=None,
            intent=SessionIntent.THRESHOLD,
            duration_minutes=60,
            load=LoadCategory.HIGH,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user", auto_copy_to_zwift=False)
            file_path = exporter.export_workout(
                workout=sample_workout,
                session=session,
                athlete=sample_athlete,
            )

            # Should use today's date
            assert file_path.exists()
            today_str = date.today().strftime("%Y-%m-%d")
            assert today_str in file_path.name

    def test_export_workout_different_step_types(self, sample_athlete):
        """Test exporting workout with different step types."""
        workout = Workout(
            name="Mixed Workout",
            steps=[
                WorkoutStep(
                    step_type=StepType.WARMUP,
                    duration_seconds=600,
                    power_target_percent_ftp=55.0,
                ),
                WorkoutStep(
                    step_type=StepType.STEADY,
                    duration_seconds=1800,
                    power_target_percent_ftp=65.0,
                ),
                WorkoutStep(
                    step_type=StepType.RECOVERY,
                    duration_seconds=300,
                    power_target_percent_ftp=50.0,
                ),
                WorkoutStep(
                    step_type=StepType.COOLDOWN,
                    duration_seconds=300,
                    power_target_percent_ftp=55.0,
                ),
            ],
            total_duration_seconds=3000,
        )
        session = PlannedSession(
            day_of_week=0,
            date=date(2024, 1, 15),
            intent=SessionIntent.ENDURANCE,
            duration_minutes=50,
            load=LoadCategory.LOW,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ZwiftExporter(zwift_path=tmpdir, user_id="test_user", auto_copy_to_zwift=False)
            file_path = exporter.export_workout(
                workout=workout,
                session=session,
                athlete=sample_athlete,
            )

            # Should successfully export
            assert file_path.exists()

            # Parse and verify structure
            tree = ET.parse(file_path)
            root = tree.getroot()
            workout_elem = root.find("workout")
            blocks = list(workout_elem)

            # Should have blocks for each step type
            block_tags = [b.tag for b in blocks]
            assert "Warmup" in block_tags
            assert "SteadyState" in block_tags
            assert "Cooldown" in block_tags
