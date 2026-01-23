"""Tests for calendar exporter."""

import tempfile
from datetime import date, datetime, time
from pathlib import Path

import pytest
from icalendar import Calendar

from opencyclecoach.exporters.calendar import CalendarExporter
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
            ),
            WorkoutStep(
                step_type=StepType.INTERVAL,
                duration_seconds=1200,
                power_target_percent_ftp=90.0,
            ),
            WorkoutStep(
                step_type=StepType.COOLDOWN,
                duration_seconds=300,
                power_target_percent_ftp=55.0,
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


class TestCalendarExporter:
    """Test suite for CalendarExporter."""

    def test_exporter_creation(self):
        """Test exporter creation with custom path."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            assert exporter.output_dir == Path(tmpdir)
            assert exporter.output_dir.exists()

    def test_exporter_creation_default_path(self):
        """Test exporter creation with default path."""
        exporter = CalendarExporter()
        # Should use default output directory
        assert exporter.output_dir is not None

    def test_export_session(self, sample_session, sample_athlete, sample_workout):
        """Test exporting a single session to iCal file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_session(
                session=sample_session,
                athlete=sample_athlete,
                workout=sample_workout,
            )

            assert file_path.exists()
            assert file_path.suffix == ".ics"

    def test_export_session_filename_format(self, sample_session, sample_athlete, sample_workout):
        """Test that exported file has correct naming format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_session(
                session=sample_session,
                athlete=sample_athlete,
                workout=sample_workout,
            )

            # Format: YYYY-MM-DD_<sessionType>_<duration>min.ics
            filename = file_path.name
            assert filename.startswith("2024-01-15_")
            assert filename.endswith("_60min.ics")
            assert "threshold" in filename.lower()

    def test_export_session_ical_format(self, sample_session, sample_athlete, sample_workout):
        """Test that exported file is valid iCal format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_session(
                session=sample_session,
                athlete=sample_athlete,
                workout=sample_workout,
            )

            # Parse iCal file
            with open(file_path, "rb") as f:
                cal = Calendar.from_ical(f.read())

            assert cal is not None
            assert "prodid" in cal
            assert "version" in cal

    def test_export_session_event_details(self, sample_session, sample_athlete, sample_workout):
        """Test that exported event has correct details."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_session(
                session=sample_session,
                athlete=sample_athlete,
                workout=sample_workout,
            )

            # Parse iCal file
            with open(file_path, "rb") as f:
                cal = Calendar.from_ical(f.read())

            # Get event
            events = [comp for comp in cal.walk() if comp.name == "VEVENT"]
            assert len(events) == 1

            event = events[0]
            assert "summary" in event
            assert "dtstart" in event
            assert "dtend" in event
            assert "description" in event

    def test_export_session_without_workout(self, sample_session, sample_athlete):
        """Test exporting session without workout details."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_session(
                session=sample_session,
                athlete=sample_athlete,
                workout=None,
            )

            assert file_path.exists()

            # Parse and check description mentions workout will be generated
            with open(file_path, "rb") as f:
                cal = Calendar.from_ical(f.read())

            events = [comp for comp in cal.walk() if comp.name == "VEVENT"]
            event = events[0]
            description = event.get("description")
            assert description is not None

    def test_export_week(self, sample_athlete):
        """Test exporting multiple sessions (week) to iCal file."""
        sessions = [
            PlannedSession(
                day_of_week=0,
                date=date(2024, 1, 15),
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=2,
                date=date(2024, 1, 17),
                intent=SessionIntent.ENDURANCE,
                duration_minutes=120,
                load=LoadCategory.LOW,
            ),
            PlannedSession(
                day_of_week=4,
                date=date(2024, 1, 19),
                intent=SessionIntent.VO2_MAX,
                duration_minutes=45,
                load=LoadCategory.HIGH,
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_week(
                sessions=sessions,
                athlete=sample_athlete,
            )

            assert file_path.exists()
            assert file_path.suffix == ".ics"

            # Parse and verify multiple events
            with open(file_path, "rb") as f:
                cal = Calendar.from_ical(f.read())

            events = [comp for comp in cal.walk() if comp.name == "VEVENT"]
            assert len(events) == 3

    def test_export_week_with_workouts(self, sample_athlete, sample_workout):
        """Test exporting week with workout details."""
        sessions = [
            PlannedSession(
                day_of_week=0,
                date=date(2024, 1, 15),
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
                workout_id="workout1",
            ),
        ]

        workouts = {"workout1": sample_workout}

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_week(
                sessions=sessions,
                athlete=sample_athlete,
                workouts=workouts,
            )

            assert file_path.exists()

            # Parse and check description includes workout details
            with open(file_path, "rb") as f:
                cal = Calendar.from_ical(f.read())

            events = [comp for comp in cal.walk() if comp.name == "VEVENT"]
            event = events[0]
            description = event.get("description")
            assert description is not None
            assert "Workout Structure" in str(description)

    def test_export_week_custom_filename(self, sample_athlete):
        """Test exporting week with custom filename."""
        sessions = [
            PlannedSession(
                day_of_week=0,
                date=date(2024, 1, 15),
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_week(
                sessions=sessions,
                athlete=sample_athlete,
                filename="custom_week.ics",
            )

            assert file_path.name == "custom_week.ics"

    def test_export_week_auto_filename(self, sample_athlete):
        """Test exporting week with auto-generated filename."""
        sessions = [
            PlannedSession(
                day_of_week=0,
                date=date(2024, 1, 15),
                intent=SessionIntent.THRESHOLD,
                duration_minutes=60,
                load=LoadCategory.HIGH,
            ),
            PlannedSession(
                day_of_week=6,
                date=date(2024, 1, 21),
                intent=SessionIntent.ENDURANCE,
                duration_minutes=120,
                load=LoadCategory.LOW,
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_week(
                sessions=sessions,
                athlete=sample_athlete,
            )

            # Should use date range
            filename = file_path.name
            assert "2024-01-15" in filename
            assert "2024-01-21" in filename or "week" in filename.lower()

    def test_export_session_event_timing(self, sample_session, sample_athlete, sample_workout):
        """Test that event timing is correct."""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))
            file_path = exporter.export_session(
                session=sample_session,
                athlete=sample_athlete,
                workout=sample_workout,
            )

            with open(file_path, "rb") as f:
                cal = Calendar.from_ical(f.read())

            events = [comp for comp in cal.walk() if comp.name == "VEVENT"]
            event = events[0]

            dtstart = event.get("dtstart").dt
            dtend = event.get("dtend").dt

            # Should start at 9:00 AM (default)
            assert dtstart.time() == time(9, 0)
            # Should end 60 minutes later
            duration = dtend - dtstart
            assert duration.total_seconds() == 3600  # 60 minutes

    def test_export_session_priority(self, sample_athlete):
        """Test that event priority is set based on load."""
        high_load_session = PlannedSession(
            day_of_week=0,
            date=date(2024, 1, 15),
            intent=SessionIntent.THRESHOLD,
            duration_minutes=60,
            load=LoadCategory.HIGH,
        )

        low_load_session = PlannedSession(
            day_of_week=1,
            date=date(2024, 1, 16),
            intent=SessionIntent.ENDURANCE,
            duration_minutes=120,
            load=LoadCategory.LOW,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = CalendarExporter(output_dir=Path(tmpdir))

            high_file = exporter.export_session(
                session=high_load_session,
                athlete=sample_athlete,
            )
            low_file = exporter.export_session(
                session=low_load_session,
                athlete=sample_athlete,
            )

            # Parse and check priorities
            with open(high_file, "rb") as f:
                high_cal = Calendar.from_ical(f.read())
            with open(low_file, "rb") as f:
                low_cal = Calendar.from_ical(f.read())

            high_event = [comp for comp in high_cal.walk() if comp.name == "VEVENT"][0]
            low_event = [comp for comp in low_cal.walk() if comp.name == "VEVENT"][0]

            high_priority = high_event.get("priority")
            low_priority = low_event.get("priority")

            # High load should have higher priority (lower number)
            assert high_priority < low_priority
