"""Zwift .zwo file format exporter."""

import os
import shutil
import warnings
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Optional

from opencyclecoach.models.plan import PlannedSession, SessionIntent
from opencyclecoach.models.profile import Athlete
from opencyclecoach.models.workout import StepType, Workout, WorkoutStep


def _get_enum_value(enum_or_str):
    """Get the value from an enum or return the string if it's already a string."""
    if isinstance(enum_or_str, str):
        return enum_or_str
    return enum_or_str.value


class ZwiftExporter:
    """Exports workouts to Zwift .zwo XML file format."""

    def __init__(
        self,
        zwift_path: Optional[str] = None,
        user_id: Optional[str] = None,
        auto_copy_to_zwift: bool = True,
    ):
        """Initialize exporter with Zwift directory path and user ID.

        Args:
            zwift_path: Base path to Zwift workout directory (if None, uses default Zwift directory)
            user_id: User identifier for subdirectory (optional)
            auto_copy_to_zwift: If True, automatically copy files to Zwift's default workout directory
        """
        if zwift_path is None:
            # Use default Zwift workout directory
            zwift_path = str(ZwiftExporter._get_default_zwift_workout_dir())
        self.zwift_path = Path(zwift_path)
        self.user_id = user_id
        self.auto_copy_to_zwift = auto_copy_to_zwift

        # Local workout directory (for storing generated files)
        if user_id:
            self.workout_dir = self.zwift_path / user_id
        else:
            self.workout_dir = self.zwift_path
        self.workout_dir.mkdir(parents=True, exist_ok=True)

        # Zwift's default workout directory (for auto-copy)
        if self.auto_copy_to_zwift:
            self.zwift_default_dir = ZwiftExporter._get_default_zwift_workout_dir()
            self.zwift_default_dir.mkdir(parents=True, exist_ok=True)
        else:
            self.zwift_default_dir = None

    @staticmethod
    def _get_default_zwift_workout_dir() -> Path:
        """Get the default Zwift workout directory based on the operating system.

        Returns:
            Path to Zwift's default workout directory

        Raises:
            OSError: If the platform is not supported
        """
        home = Path.home()
        platform = os.name

        if platform == "posix":  # macOS and Linux
            # macOS: ~/Documents/Zwift/Workouts/
            # Linux: ~/Documents/Zwift/Workouts/ (if Zwift runs on Linux)
            zwift_dir = home / "Documents" / "Zwift" / "Workouts"
        elif platform == "nt":  # Windows
            # Windows: %Documents%\Zwift\Workouts\
            zwift_dir = home / "Documents" / "Zwift" / "Workouts"
        else:
            raise OSError(f"Unsupported platform: {platform}")

        return zwift_dir

    def export_workout(
        self,
        workout: Workout,
        session: PlannedSession,
        athlete: Athlete,
        author: str = "OpenCycleCoach",
    ) -> Path:
        """Export a workout to a .zwo file.

        Args:
            workout: Workout to export
            session: Planned session metadata (for filename and date)
            athlete: Athlete profile (for FTP calculation)
            author: Author name for workout file

        Returns:
            Path to the generated .zwo file
        """
        # Generate filename: YYYY-MM-DD_<sessionType>_<duration>min.zwo
        session_type = _get_enum_value(session.intent)
        duration_min = session.duration_minutes
        date_str = session.date.strftime("%Y-%m-%d") if session.date else date.today().strftime("%Y-%m-%d")
        filename = f"{date_str}_{session_type}_{duration_min}min.zwo"

        file_path = self.workout_dir / filename

        # Create XML structure
        root = ET.Element("workout_file")
        ET.SubElement(root, "author").text = author
        ET.SubElement(root, "name").text = workout.name
        if workout.description:
            ET.SubElement(root, "description").text = workout.description
        ET.SubElement(root, "sportType").text = "bike"

        # Create workout element
        workout_elem = ET.SubElement(root, "workout")

        # Convert workout steps to ZWO blocks
        for step in workout.steps:
            self._add_workout_step(workout_elem, step, athlete.ftp)

        # Write XML to file
        tree = ET.ElementTree(root)
        # Format XML (ET.indent is Python 3.9+, so we format manually for compatibility)
        self._format_xml(root)
        tree.write(file_path, encoding="utf-8", xml_declaration=True)

        # Auto-copy to Zwift's default workout directory if enabled
        if self.auto_copy_to_zwift and self.zwift_default_dir:
            try:
                zwift_file_path = self.zwift_default_dir / filename
                shutil.copy2(file_path, zwift_file_path)
            except (OSError, shutil.Error) as e:
                # Log warning but don't fail - the file was still created in the local directory
                warnings.warn(
                    f"Failed to copy workout to Zwift directory: {e}. "
                    f"File saved to {file_path}",
                    UserWarning,
                )

        return file_path

    def _format_xml(self, elem: ET.Element, level: int = 0) -> None:
        """Format XML element with indentation (Python 3.8 compatible).

        Args:
            elem: XML element to format
            level: Current indentation level
        """
        indent = "\n" + "  " * level
        if len(elem):
            if not elem.text or not elem.text.strip():
                elem.text = indent + "  "
            if not elem.tail or not elem.tail.strip():
                elem.tail = indent
            for child in elem:
                self._format_xml(child, level + 1)
                if not child.tail or not child.tail.strip():
                    child.tail = indent + "  "
            if not elem.tail or not elem.tail.strip():
                elem.tail = indent
        else:
            if level and (not elem.tail or not elem.tail.strip()):
                elem.tail = indent

    def _add_workout_step(self, workout_elem: ET.Element, step: WorkoutStep, ftp: int) -> None:
        """Add a workout step as a ZWO block element.

        Args:
            workout_elem: Parent workout XML element
            step: Workout step to convert
            ftp: Athlete FTP for power percentage calculation
        """
        # Get power in watts and convert to FTP percentage
        power_watts = step.get_power_watts(ftp)
        power_percent = None
        if power_watts is not None:
            power_percent = round((power_watts / ftp) * 100, 1)

        duration = step.duration_seconds

        # Map step types to ZWO block types
        if step.step_type == StepType.WARMUP:
            self._add_warmup(workout_elem, duration, power_percent, step.cadence_target)
        elif step.step_type == StepType.COOLDOWN:
            self._add_cooldown(workout_elem, duration, power_percent, step.cadence_target)
        elif step.step_type == StepType.INTERVAL:
            # For intervals, use SteadyState (can be enhanced later for interval repeats)
            self._add_steadystate(workout_elem, duration, power_percent, step.cadence_target)
        elif step.step_type == StepType.RECOVERY:
            # Recovery is typically lower power
            self._add_steadystate(workout_elem, duration, power_percent, step.cadence_target)
        elif step.step_type == StepType.STEADY:
            self._add_steadystate(workout_elem, duration, power_percent, step.cadence_target)
        else:
            # Default to SteadyState for unknown types
            self._add_steadystate(workout_elem, duration, power_percent, step.cadence_target)

    def _add_steadystate(
        self,
        workout_elem: ET.Element,
        duration: int,
        power_percent: Optional[float],
        cadence: Optional[int],
    ) -> None:
        """Add a SteadyState block (constant power).

        Args:
            workout_elem: Parent workout XML element
            duration: Duration in seconds
            power_percent: Power as percentage of FTP (None for free ride)
            cadence: Target cadence in RPM (optional)
        """
        block = ET.SubElement(workout_elem, "SteadyState")
        block.set("Duration", str(duration))
        if power_percent is not None:
            block.set("Power", str(power_percent))
        else:
            # Free ride - no power target
            block.set("Power", "0")
        if cadence is not None:
            block.set("Cadence", str(cadence))

    def _add_warmup(
        self,
        workout_elem: ET.Element,
        duration: int,
        power_percent: Optional[float],
        cadence: Optional[int],
    ) -> None:
        """Add a Warmup block (ramp from low to target power).

        Args:
            workout_elem: Parent workout XML element
            duration: Duration in seconds
            power_percent: Target power as percentage of FTP (None for free ride)
            cadence: Target cadence in RPM (optional)
        """
        block = ET.SubElement(workout_elem, "Warmup")
        block.set("Duration", str(duration))
        if power_percent is not None:
            # Warmup typically ramps from 50% to target power
            block.set("PowerLow", str(round(power_percent * 0.5, 1)))
            block.set("PowerHigh", str(power_percent))
        else:
            block.set("PowerLow", "0")
            block.set("PowerHigh", "0")
        if cadence is not None:
            block.set("Cadence", str(cadence))

    def _add_cooldown(
        self,
        workout_elem: ET.Element,
        duration: int,
        power_percent: Optional[float],
        cadence: Optional[int],
    ) -> None:
        """Add a Cooldown block (ramp from target to low power).

        Args:
            workout_elem: Parent workout XML element
            duration: Duration in seconds
            power_percent: Starting power as percentage of FTP (None for free ride)
            cadence: Target cadence in RPM (optional)
        """
        block = ET.SubElement(workout_elem, "Cooldown")
        block.set("Duration", str(duration))
        if power_percent is not None:
            # Cooldown typically ramps from current power to 50%
            block.set("PowerLow", str(round(power_percent * 0.5, 1)))
            block.set("PowerHigh", str(power_percent))
        else:
            block.set("PowerLow", "0")
            block.set("PowerHigh", "0")
        if cadence is not None:
            block.set("Cadence", str(cadence))

    def export_session(
        self,
        session: PlannedSession,
        workout: Workout,
        athlete: Athlete,
        author: str = "OpenCycleCoach",
    ) -> Path:
        """Export a planned session with its workout to a .zwo file.

        Convenience method that combines session and workout export.

        Args:
            session: Planned session to export
            workout: Workout for the session
            athlete: Athlete profile
            author: Author name for workout file

        Returns:
            Path to the generated .zwo file
        """
        return self.export_workout(workout, session, athlete, author)
