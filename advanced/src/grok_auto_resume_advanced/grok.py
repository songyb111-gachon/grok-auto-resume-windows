"""Advanced-only boundary for a closed Grok session."""
from grok_auto_resume.grok import MeasurementPending


def resume_closed_session(*, enabled: bool = False):
    if enabled is not True:
        raise PermissionError("Advanced closed-session recovery is disabled")
    # A post-send receipt cannot prevent an invocation from choosing a restored child.
    # There is no admissible strict-ID and single-writer proof to accept yet.
    raise MeasurementPending("closed-session continuation", "G-M1", "G-M4", "G-M5", "G-M7", "G-M8", "G-M9")
