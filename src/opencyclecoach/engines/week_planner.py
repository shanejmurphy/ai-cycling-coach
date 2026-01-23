"""Week planner for generating weekly session structures."""

from typing import List, Optional

from opencyclecoach.engines.constraints import ConstraintEngine
from opencyclecoach.models.plan import LoadCategory, PlannedSession, SessionIntent
from opencyclecoach.models.profile import Availability, Preferences, UserProfile


class WeekPlanner:
    """Planner for generating weekly training session structures."""

    def __init__(
        self,
        constraint_engine: Optional[ConstraintEngine] = None,
        preferences: Optional[Preferences] = None,
    ):
        """
        Initialize the week planner.

        Args:
            constraint_engine: Constraint engine for validation. If None, creates one.
            preferences: User preferences. If None, uses default preferences.
        """
        if preferences is None:
            preferences = Preferences()
        if constraint_engine is None:
            constraint_engine = ConstraintEngine(preferences)
        self.constraint_engine = constraint_engine
        self.preferences = preferences

    def plan_week(
        self,
        target_minutes: int,
        available_days: List[int],
        week_index: int = 0,
        profile: Optional[UserProfile] = None,
        block_focus: Optional[str] = None,
    ) -> List[PlannedSession]:
        """
        Generate a week plan with sessions satisfying all constraints.

        Args:
            target_minutes: Target total training minutes for the week
            available_days: List of available days (0=Monday, 6=Sunday)
            week_index: Week index within block (0-based) for progression
            profile: Optional user profile for preferences and availability
            block_focus: Optional block focus type (base, build, peak, etc.)

        Returns:
            List of PlannedSession objects satisfying all constraints

        Raises:
            ValueError: If constraints cannot be satisfied
        """
        # Validate inputs first (before using profile defaults)
        if not available_days:
            raise ValueError("At least one available day must be provided")
        if target_minutes <= 0:
            raise ValueError("Target minutes must be positive")

        # Use profile preferences if available
        # Create a modified profile copy with the passed available_days for constraint validation
        validation_profile = profile
        if profile and available_days != profile.availability.available_days:
            # Create a copy of the profile with modified available_days
            from opencyclecoach.models.profile import Availability
            modified_availability = Availability(
                days_per_week=len(available_days),
                hours_per_week=profile.availability.hours_per_week,
                available_days=available_days,
                preferred_long_ride_day=profile.availability.preferred_long_ride_day,
            )
            validation_profile = profile.model_copy(
                update={"availability": modified_availability}
            )
        
        if profile:
            self.preferences = profile.preferences
            self.constraint_engine = ConstraintEngine(profile.preferences)
            # Use profile available_days only if not explicitly provided
            # This allows tests to override profile availability
            # But only if the passed available_days is empty and profile has days
            if not available_days and profile.availability.available_days:
                available_days = profile.availability.available_days

        # Determine number of sessions
        # Use profile availability if available, otherwise use all available days
        if profile and profile.availability:
            num_sessions = min(len(available_days), profile.availability.days_per_week)
        else:
            num_sessions = len(available_days)
        
        # Generate initial session plan
        sessions = self._generate_initial_plan(
            target_minutes=target_minutes,
            available_days=available_days,
            num_sessions=num_sessions,
            week_index=week_index,
            profile=profile,
            block_focus=block_focus,
        )

        # Validate and adjust until constraints are satisfied
        max_iterations = 100
        iteration = 0
        while iteration < max_iterations:
            violations = self.constraint_engine.validate_sessions(sessions, validation_profile)
            # Filter out warnings - we only need to fix errors
            errors = [v for v in violations if v.severity == "error"]
            
            if not errors:
                # All constraints satisfied
                break

            # Try to fix violations
            sessions = self._fix_violations(sessions, errors, available_days, target_minutes)
            iteration += 1

        # Final validation
        final_violations = self.constraint_engine.validate_sessions(sessions, validation_profile)
        errors = [v for v in final_violations if v.severity == "error"]
        if errors:
            raise ValueError(
                f"Could not satisfy all constraints after {max_iterations} iterations. "
                f"Remaining violations: {[v.message for v in errors]}"
            )

        # Adjust durations to match target minutes
        sessions = self._adjust_durations(sessions, target_minutes)

        return sorted(sessions, key=lambda s: s.day_of_week)

    def _generate_initial_plan(
        self,
        target_minutes: int,
        available_days: List[int],
        num_sessions: int,
        week_index: int,
        profile: Optional[UserProfile],
        block_focus: Optional[str],
    ) -> List[PlannedSession]:
        """Generate an initial session plan."""
        sessions: List[PlannedSession] = []
        available_days_sorted = sorted(available_days)

        # Determine number of hard sessions based on preferences and block focus
        max_hard = self.preferences.max_hard_sessions_per_week
        if block_focus == "base":
            # Base phase: fewer hard sessions, more endurance
            num_hard = min(1, max_hard)
        elif block_focus == "build":
            # Build phase: moderate hard sessions
            num_hard = min(2, max_hard)
        elif block_focus == "peak":
            # Peak phase: more hard sessions
            num_hard = min(3, max_hard)
        else:
            # Default: use preference
            num_hard = min(2, max_hard)

        # Ensure we have enough days for hard sessions with spacing
        min_days_needed = num_hard * (self.preferences.min_rest_days_between_hard + 2)
        if len(available_days_sorted) < min_days_needed and num_hard > 0:
            num_hard = max(0, len(available_days_sorted) // (self.preferences.min_rest_days_between_hard + 2))

        # Place hard sessions first (with proper spacing)
        hard_days = self._select_hard_days(
            available_days_sorted, num_hard, profile
        )
        remaining_days = [d for d in available_days_sorted if d not in hard_days]

        # Determine hard session types based on block focus
        hard_intents = self._get_hard_intents(block_focus, num_hard)

        # Create hard sessions
        for i, day in enumerate(hard_days):
            intent = hard_intents[i] if i < len(hard_intents) else SessionIntent.THRESHOLD
            duration = self._estimate_hard_duration(target_minutes, num_sessions)
            sessions.append(
                PlannedSession(
                    day_of_week=day,
                    intent=intent,
                    duration_minutes=duration,
                    load=LoadCategory.HIGH,
                )
            )

        # Determine long ride day
        long_ride_day = None
        if profile and profile.availability.preferred_long_ride_day:
            if profile.availability.preferred_long_ride_day in remaining_days:
                long_ride_day = profile.availability.preferred_long_ride_day
            elif profile.availability.preferred_long_ride_day in available_days_sorted:
                # Prefer long ride day even if it means replacing a hard session
                long_ride_day = profile.availability.preferred_long_ride_day

        # Fill remaining days with appropriate sessions
        for day in remaining_days:
            # Check if this is a no-intensity day
            if day in self.preferences.no_intensity_days:
                # Only recovery, rest, or endurance allowed
                if len(sessions) < num_sessions - 1:  # Don't make last session rest
                    intent = SessionIntent.RECOVERY
                    duration = self._estimate_recovery_duration(target_minutes, num_sessions)
                    load = LoadCategory.LOW
                else:
                    intent = SessionIntent.ENDURANCE
                    duration = self._estimate_endurance_duration(target_minutes, num_sessions, long_ride_day == day)
                    load = LoadCategory.LOW
            elif day == long_ride_day:
                # Long endurance ride
                intent = SessionIntent.ENDURANCE
                duration = self._estimate_endurance_duration(target_minutes, num_sessions, is_long_ride=True)
                load = LoadCategory.MODERATE
            else:
                # Regular endurance or recovery
                if len(sessions) < num_sessions - 1:
                    # Mix of endurance and recovery
                    if len([s for s in sessions if s.intent == SessionIntent.ENDURANCE]) < num_sessions - num_hard - 1:
                        intent = SessionIntent.ENDURANCE
                        duration = self._estimate_endurance_duration(target_minutes, num_sessions, is_long_ride=False)
                        load = LoadCategory.LOW
                    else:
                        intent = SessionIntent.RECOVERY
                        duration = self._estimate_recovery_duration(target_minutes, num_sessions)
                        load = LoadCategory.LOW
                else:
                    # Last session should be endurance
                    intent = SessionIntent.ENDURANCE
                    duration = self._estimate_endurance_duration(target_minutes, num_sessions, is_long_ride=False)
                    load = LoadCategory.LOW

            sessions.append(
                PlannedSession(
                    day_of_week=day,
                    intent=intent,
                    duration_minutes=duration,
                    load=load,
                )
            )

        return sessions

    def _select_hard_days(
        self, available_days: List[int], num_hard: int, profile: Optional[UserProfile]
    ) -> List[int]:
        """Select days for hard sessions with proper spacing."""
        if num_hard == 0:
            return []

        hard_days: List[int] = []
        remaining_days = available_days.copy()

        # Filter out no-intensity days
        remaining_days = [d for d in remaining_days if d not in self.preferences.no_intensity_days]

        if not remaining_days:
            return []  # No valid days for hard sessions

        # Prefer preferred hard days if available
        preferred = self.preferences.preferred_hard_days
        if preferred:
            preferred_available = [d for d in preferred if d in remaining_days]
            if preferred_available:
                # Use preferred days first
                for day in preferred_available[:num_hard]:
                    if self._can_place_hard_day(day, hard_days, available_days):
                        hard_days.append(day)
                        remaining_days.remove(day)
                        if len(hard_days) >= num_hard:
                            break

        # Fill remaining hard sessions with proper spacing
        while len(hard_days) < num_hard and remaining_days:
            # Find a day with sufficient spacing from existing hard days
            best_day = None
            best_spacing = -1

            for day in remaining_days:
                if not self._can_place_hard_day(day, hard_days, available_days):
                    continue
                
                # Calculate minimum spacing from existing hard days
                min_spacing = min(
                    self._days_between(day, hd, available_days) for hd in hard_days
                ) if hard_days else 999

                if min_spacing > best_spacing:
                    best_spacing = min_spacing
                    best_day = day

            if best_day is not None:
                hard_days.append(best_day)
                remaining_days.remove(best_day)
            else:
                # Can't place more hard sessions with proper spacing
                break

        return sorted(hard_days)

    def _can_place_hard_day(
        self, day: int, existing_hard_days: List[int], available_days: List[int]
    ) -> bool:
        """Check if a hard session can be placed on this day with proper spacing."""
        if not existing_hard_days:
            return True

        min_rest = self.preferences.min_rest_days_between_hard
        for existing_day in existing_hard_days:
            spacing = self._days_between(existing_day, day, available_days)
            if spacing <= min_rest:
                return False
        return True

    def _days_between(self, day1: int, day2: int, available_days: List[int]) -> int:
        """Calculate number of days between two days, considering only available days."""
        if day1 == day2:
            return 0

        # Sort days to handle wrap-around
        all_days = sorted(available_days)
        idx1 = all_days.index(day1)
        idx2 = all_days.index(day2)

        if idx2 > idx1:
            # Direct path
            return idx2 - idx1 - 1
        else:
            # Wrap around
            return (len(all_days) - idx1 - 1) + idx2

    def _get_hard_intents(self, block_focus: Optional[str], num_hard: int) -> List[SessionIntent]:
        """Get appropriate hard session intents based on block focus."""
        if num_hard == 0:
            return []

        intents: List[SessionIntent] = []
        
        if block_focus == "base":
            # Base phase: more threshold work
            intents = [SessionIntent.THRESHOLD] * num_hard
        elif block_focus == "build":
            # Build phase: mix of threshold and VO2
            intents = [SessionIntent.THRESHOLD, SessionIntent.VO2_MAX] * ((num_hard + 1) // 2)
            intents = intents[:num_hard]
        elif block_focus == "peak":
            # Peak phase: more VO2 work
            intents = [SessionIntent.VO2_MAX] * num_hard
        else:
            # Default: mix
            intents = [SessionIntent.THRESHOLD] * num_hard

        return intents

    def _estimate_hard_duration(self, target_minutes: int, num_sessions: int) -> int:
        """Estimate duration for hard sessions."""
        # Hard sessions typically 45-90 minutes
        avg_per_session = target_minutes / num_sessions
        if avg_per_session < 60:
            return 45
        elif avg_per_session < 90:
            return 60
        else:
            return 75

    def _estimate_endurance_duration(
        self, target_minutes: int, num_sessions: int, is_long_ride: bool = False
    ) -> int:
        """Estimate duration for endurance sessions."""
        if is_long_ride:
            # Long rides: 2-4 hours
            return 180
        else:
            # Regular endurance: 60-120 minutes
            avg_per_session = target_minutes / num_sessions
            if avg_per_session < 60:
                return 60
            elif avg_per_session < 90:
                return 75
            else:
                return 90

    def _estimate_recovery_duration(self, target_minutes: int, num_sessions: int) -> int:
        """Estimate duration for recovery sessions."""
        # Recovery sessions: 30-60 minutes
        return 45

    def _fix_violations(
        self,
        sessions: List[PlannedSession],
        violations: List,
        available_days: List[int],
        target_minutes: int,
    ) -> List[PlannedSession]:
        """Attempt to fix constraint violations by adjusting sessions."""
        # Create a copy to modify
        fixed_sessions = [s.model_copy() for s in sessions]

        for violation in violations:
            if violation.rule_name == "max_hard_sessions_per_week":
                # Remove excess hard sessions
                hard_sessions = [
                    (i, s)
                    for i, s in enumerate(fixed_sessions)
                    if self.constraint_engine.is_hard_session(s)
                ]
                excess = len(hard_sessions) - self.preferences.max_hard_sessions_per_week
                for _ in range(excess):
                    if hard_sessions:
                        idx, _ = hard_sessions.pop()
                        # Convert to endurance
                        fixed_sessions[idx].intent = SessionIntent.ENDURANCE
                        fixed_sessions[idx].load = LoadCategory.LOW

            elif violation.rule_name == "min_rest_days_between_hard":
                # Move hard sessions to create more spacing
                hard_sessions = [
                    (i, s)
                    for i, s in enumerate(fixed_sessions)
                    if self.constraint_engine.is_hard_session(s)
                ]
                if len(hard_sessions) > 1:
                    # Try moving one of the hard sessions
                    idx, session = hard_sessions[0]
                    # Find a better day
                    for day in available_days:
                        if day != session.day_of_week and day not in self.preferences.no_intensity_days:
                            test_sessions = [s.model_copy() for s in fixed_sessions]
                            test_sessions[idx].day_of_week = day
                            test_violations = self.constraint_engine.validate_sessions(test_sessions)
                            if not any(v.rule_name == "min_rest_days_between_hard" and v.severity == "error" for v in test_violations):
                                fixed_sessions[idx].day_of_week = day
                                break

            elif violation.rule_name == "no_intensity_days":
                # Convert intensity sessions on no-intensity days to recovery/endurance
                for idx in violation.affected_sessions:
                    if idx < len(fixed_sessions):
                        if self.constraint_engine.is_intensity_session(fixed_sessions[idx]):
                            fixed_sessions[idx].intent = SessionIntent.ENDURANCE
                            fixed_sessions[idx].load = LoadCategory.LOW

            elif violation.rule_name == "availability":
                # Move sessions to available days
                for idx in violation.affected_sessions:
                    if idx < len(fixed_sessions):
                        session = fixed_sessions[idx]
                        # Find an available day that's not already used
                        used_days = {s.day_of_week for s in fixed_sessions if s != session}
                        for day in available_days:
                            if day not in used_days:
                                fixed_sessions[idx].day_of_week = day
                                break

        return fixed_sessions

    def _adjust_durations(
        self, sessions: List[PlannedSession], target_minutes: int
    ) -> List[PlannedSession]:
        """Adjust session durations to match target minutes."""
        if not sessions:
            return sessions

        current_total = sum(s.duration_minutes for s in sessions)
        if current_total == target_minutes:
            return sessions

        # Create copies
        adjusted = [s.model_copy() for s in sessions]

        # Calculate adjustment needed
        diff = target_minutes - current_total

        if diff > 0:
            # Increase durations proportionally
            # Prioritize endurance sessions for increases
            endurance_sessions = [i for i, s in enumerate(adjusted) if s.intent == SessionIntent.ENDURANCE]
            if endurance_sessions:
                per_session = diff // len(endurance_sessions)
                remainder = diff % len(endurance_sessions)
                for i, idx in enumerate(endurance_sessions):
                    adjusted[idx].duration_minutes += per_session + (1 if i < remainder else 0)
            else:
                # Distribute evenly
                per_session = diff // len(adjusted)
                remainder = diff % len(adjusted)
                for i in range(len(adjusted)):
                    adjusted[i].duration_minutes += per_session + (1 if i < remainder else 0)
        else:
            # Decrease durations, but maintain minimums
            abs_diff = abs(diff)
            # Sort by duration (descending) to reduce largest first
            sorted_indices = sorted(
                range(len(adjusted)),
                key=lambda i: adjusted[i].duration_minutes,
                reverse=True,
            )

            for idx in sorted_indices:
                if abs_diff <= 0:
                    break
                min_duration = 30  # Minimum session duration
                reduction = min(abs_diff, adjusted[idx].duration_minutes - min_duration)
                adjusted[idx].duration_minutes -= reduction
                abs_diff -= reduction

        return adjusted
