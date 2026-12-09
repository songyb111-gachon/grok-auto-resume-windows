"""Grok Build capabilities that await the Windows measurements in plans/MEASUREMENTS.md."""
from __future__ import annotations

from .windows import AdapterError


class MeasurementPending(AdapterError):
    def __init__(self, capability: str, *measurements: str):
        self.capability = capability
        self.measurements = measurements
        super().__init__(f"Grok Build {capability} unavailable pending {', '.join(measurements)}")


def read_sessions():
    raise MeasurementPending("session reading", "G-M1", "G-M10")


def classify_stop():
    raise MeasurementPending("subscription limit detection", "G-M2", "G-M6")


def read_usage():
    raise MeasurementPending("same-bucket included usage read", "G-M3", "G-M8", "G-M9")


def send_held_session():
    raise MeasurementPending("held-session continuation", "G-M4", "G-M7", "G-M8", "G-M9")


def locate_binary():
    raise MeasurementPending("verified Windows executable", "G-M8", "G-M10")


def verify_included_usage():
    raise MeasurementPending("included-only billing proof", "G-M3", "G-M9")


def confirm_delivery():
    raise MeasurementPending("delivery confirmation", "G-M5", "G-M8")


def install_hook():
    raise MeasurementPending("StopFailure hook", "G-M6", "G-M8")


def check_compatibility():
    raise MeasurementPending("compatibility registry", "G-M8", "G-M10")


RECOVERY_PENDING = MeasurementPending("automatic recovery", *(f"G-M{n}" for n in range(1, 11)))


def recovery_status() -> dict:
    return {"available": False, "reason": str(RECOVERY_PENDING),
            "measurements": list(RECOVERY_PENDING.measurements)}
