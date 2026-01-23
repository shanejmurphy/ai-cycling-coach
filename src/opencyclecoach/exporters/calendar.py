"""iCal .ics file format exporter for calendar integration."""

from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Dict, List, Optional

from icalendar import Calendar, Event
from opencyclecoach.models.plan import LoadCategory, PlannedSession, SessionIntent
from opencyclecoach.models.profile import Athlete
from opencyclecoach.models.workout import StepType, Workout, WorkoutStep


def _get_enum_value(enum_or_str):
    """Get the value from an enum or return the string if it's already a string."""
    if isinstance(enum_or_str, str):
        return enum_or_str
    return enum_or_str.value


class CalendarExporter:
    """Exports training sessions to iCal .ics file format for calendar integration."""

    def __init__(self, output_dir: Optional[Path] = None):
        """Initialize exporter with output directory.

        Args:
            output_dir: Directory to save .ics files (defaults to ./output/calendar/)
        """
        if output_dir is None:
            output_dir = Path("output") / "calendar"
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_session(
        self,
        session: PlannedSession,
        athlete: Athlete,
        workout: Optional[Workout] = None,
        calendar_name: str = "Training Plan",
    ) -> Path:
        """Export a single planned session to an iCal event.

        Args:
            session: Planned session to export
            athlete: Athlete profile (for FTP and zone calculations)
            workout: Optional workout details to include in description
            calendar_name: Name for the calendar

        Returns:
            Path to the generated .ics file
        """
        # Create a calendar with a single event
        cal = Calendar()
        cal.add("prodid", f"-//OpenCycleCoach//{calendar_name}//EN")
        cal.add("version", "2.0")
        cal.add("calscale", "GREGORIAN")
        cal.add("method", "PUBLISH")

        event = self._create_event(session, athlete, workout)
        cal.add_component(event)

        # Generate filename: YYYY-MM-DD_<sessionType>_<duration>min.ics
        date_str = session.date.strftime("%Y-%m-%d") if session.date else date.today().strftime("%Y-%m-%d")
        session_type = _get_enum_value(session.intent)
        duration_min = session.duration_minutes
        filename = f"{date_str}_{session_type}_{duration_min}min.ics"

        file_path = self.output_dir / filename

        # Write calendar to file
        with open(file_path, "wb") as f:
            f.write(cal.to_ical())

        return file_path

    def export_week(
        self,
        sessions: List[PlannedSession],
        athlete: Athlete,
        workouts: Optional[Dict[str, Workout]] = None,
        calendar_name: str = "Training Plan",
        filename: Optional[str] = None,
    ) -> Path:
        """Export multiple sessions (e.g., a week) to a single iCal file.

        Args:
            sessions: List of planned sessions to export
            athlete: Athlete profile
            workouts: Optional dictionary mapping workout_id to Workout objects
            calendar_name: Name for the calendar
            filename: Optional custom filename (defaults to week range)

        Returns:
            Path to the generated .ics file
        """
        cal = Calendar()
        cal.add("prodid", f"-//OpenCycleCoach//{calendar_name}//EN")
        cal.add("version", "2.0")
        cal.add("calscale", "GREGORIAN")
        cal.add("method", "PUBLISH")

        workouts = workouts or {}

        for session in sessions:
            workout = workouts.get(session.workout_id) if session.workout_id else None
            event = self._create_event(session, athlete, workout)
            cal.add_component(event)

        # Generate filename
        if filename is None:
            # Use date range if available
            dates = [s.date for s in sessions if s.date]
            if dates:
                start_date = min(dates)
                end_date = max(dates)
                if start_date == end_date:
                    filename = f"{start_date.strftime('%Y-%m-%d')}_week.ics"
                else:
                    filename = f"{start_date.strftime('%Y-%m-%d')}_to_{end_date.strftime('%Y-%m-%d')}.ics"
            else:
                filename = "training_plan.ics"
        else:
            if not filename.endswith(".ics"):
                filename += ".ics"

        file_path = self.output_dir / filename

        # Write calendar to file
        with open(file_path, "wb") as f:
            f.write(cal.to_ical())

        return file_path

    def _create_event(
        self,
        session: PlannedSession,
        athlete: Athlete,
        workout: Optional[Workout] = None,
    ) -> Event:
        """Create an iCal Event from a PlannedSession.

        Args:
            session: Planned session
            athlete: Athlete profile
            workout: Optional workout details

        Returns:
            iCal Event object
        """
        event = Event()

        # Set date/time
        if session.date:
            # Use the session date at 9:00 AM by default (can be customized)
            start_datetime = datetime.combine(session.date, time(9, 0))
        else:
            # Fallback to today if no date specified
            start_datetime = datetime.combine(date.today(), time(9, 0))

        duration = timedelta(minutes=session.duration_minutes)
        end_datetime = start_datetime + duration

        # Use naive datetime (floating time) - Google Calendar will interpret as user's local timezone
        # This is the most compatible approach for calendar imports
        event.add("dtstart", start_datetime)
        event.add("dtend", end_datetime)
        event.add("dtstamp", datetime.now())

        # Set summary (title)
        summary = self._format_summary(session)
        event.add("summary", summary)

        # Set description with workout details
        description = self._format_description(session, athlete, workout)
        event.add("description", description)

        # Set location (optional - could be "Zwift" or "Outdoor" based on preferences)
        event.add("location", "Training")

        # Set category
        event.add("categories", ["Training", "Cycling"])

        # Set status
        event.add("status", "CONFIRMED")

        # Set priority based on load
        priority_map = {
            LoadCategory.LOW: 5,
            LoadCategory.MODERATE: 3,
            LoadCategory.HIGH: 1,
            LoadCategory.VERY_HIGH: 1,
        }
        event.add("priority", priority_map.get(session.load, 5))

        return event

    def _format_summary(self, session: PlannedSession) -> str:
        """Format event summary (title).

        Args:
            session: Planned session

        Returns:
            Formatted summary string
        """
        intent_names = {
            SessionIntent.ENDURANCE: "Endurance Ride",
            SessionIntent.THRESHOLD: "Threshold Training",
            SessionIntent.VO2_MAX: "VO2 Max Intervals",
            SessionIntent.FTP_TEST: "FTP Test",
            SessionIntent.RECOVERY: "Recovery Ride",
            SessionIntent.REST: "Rest Day",
        }

        intent_val = _get_enum_value(session.intent)
        intent_name = intent_names.get(session.intent, intent_val.title() if isinstance(intent_val, str) else intent_val)
        duration_str = f"{session.duration_minutes} min"

        return f"{intent_name} - {duration_str}"

    def _format_description(
        self,
        session: PlannedSession,
        athlete: Athlete,
        workout: Optional[Workout] = None,
    ) -> str:
        """Format event description with workout structure, zones, and power targets.

        Args:
            session: Planned session
            athlete: Athlete profile
            workout: Optional workout details

        Returns:
            Formatted description string
        """
        lines = []

        # Session metadata
        intent_val = _get_enum_value(session.intent)
        load_val = _get_enum_value(session.load)
        lines.append(f"Session Type: {intent_val.replace('_', ' ').title()}")
        lines.append(f"Duration: {session.duration_minutes} minutes")
        lines.append(f"Load: {load_val.title()}")
        lines.append("")

        # Workout structure if available
        if workout:
            lines.append("Workout Structure:")
            lines.append("=" * 50)

            total_time_zones = self._calculate_time_in_zones(workout, athlete)
            if total_time_zones:
                lines.append("\nTime in Zones:")
                for zone, minutes in sorted(total_time_zones.items()):
                    lines.append(f"  Zone {zone}: {minutes:.1f} min")

            lines.append("\nWorkout Steps:")
            for i, step in enumerate(workout.steps, 1):
                step_desc = self._format_workout_step(step, athlete, i)
                lines.append(step_desc)

            if workout.description:
                lines.append("")
                lines.append(f"Notes: {workout.description}")
        else:
            lines.append("Workout details will be generated before the session.")

        return "\n".join(lines)

    def _format_workout_step(self, step: WorkoutStep, athlete: Athlete, step_num: int) -> str:
        """Format a single workout step for description.

        Args:
            step: Workout step
            athlete: Athlete profile
            step_num: Step number

        Returns:
            Formatted step string
        """
        duration_min = step.duration_seconds / 60.0
        step_type_val = _get_enum_value(step.step_type)
        step_type_name = step_type_val.title()

        parts = [f"{step_num}. {step_type_name}: {duration_min:.1f} min"]

        # Power target
        power_watts = step.get_power_watts(athlete.ftp)
        if power_watts is not None:
            power_percent = (power_watts / athlete.ftp) * 100
            zone = self._get_power_zone(power_percent)
            parts.append(f"Power: {power_watts}W ({power_percent:.0f}% FTP, Zone {zone})")
        elif step.power_target_percent_ftp is not None:
            zone = self._get_power_zone(step.power_target_percent_ftp)
            parts.append(f"Power: {step.power_target_percent_ftp:.0f}% FTP (Zone {zone})")
        else:
            parts.append("Power: Free ride")

        # Cadence
        if step.cadence_target:
            parts.append(f"Cadence: {step.cadence_target} RPM")

        # Description
        if step.description:
            parts.append(f"({step.description})")

        return "  " + " | ".join(parts)

    def _calculate_time_in_zones(self, workout: Workout, athlete: Athlete) -> Dict[int, float]:
        """Calculate total time spent in each power zone.

        Args:
            workout: Workout to analyze
            athlete: Athlete profile

        Returns:
            Dictionary mapping zone number to minutes in that zone
        """
        zone_times: Dict[int, float] = {}

        for step in workout.steps:
            power_watts = step.get_power_watts(athlete.ftp)
            if power_watts is None and step.power_target_percent_ftp is None:
                continue

            if power_watts is None:
                power_percent = step.power_target_percent_ftp
            else:
                power_percent = (power_watts / athlete.ftp) * 100

            zone = self._get_power_zone(power_percent)
            duration_min = step.duration_seconds / 60.0

            zone_times[zone] = zone_times.get(zone, 0.0) + duration_min

        return zone_times

    def _get_power_zone(self, power_percent_ftp: float) -> int:
        """Get power zone based on percentage of FTP.

        Standard zones:
        - Zone 1: < 55% (Recovery)
        - Zone 2: 55-75% (Endurance)
        - Zone 3: 75-90% (Tempo)
        - Zone 4: 90-105% (Threshold)
        - Zone 5: 105-120% (VO2 Max)
        - Zone 6: 120-150% (Anaerobic)
        - Zone 7: > 150% (Neuromuscular)

        Args:
            power_percent_ftp: Power as percentage of FTP

        Returns:
            Zone number (1-7)
        """
        if power_percent_ftp < 55:
            return 1
        elif power_percent_ftp < 75:
            return 2
        elif power_percent_ftp < 90:
            return 3
        elif power_percent_ftp < 105:
            return 4
        elif power_percent_ftp < 120:
            return 5
        elif power_percent_ftp < 150:
            return 6
        else:
            return 7
