"""Local Dashboard and settings while target-dependent operations are closed."""
from .. import grok, homes
from ..runtime.grok_app import preview_plug
from .errors import ControlError
from .layer import Control

_TARGET_SETTINGS = {homes.FIELD, "codex_exe"}


class GrokControl(Control):
    def __init__(self, home=None):
        super().__init__(home, plug=preview_plug())

    def get_status(self):
        status = super().get_status()
        status["recovery_gate"] = grok.recovery_status()
        status["settings"] = self.without_target_settings(status["settings"])
        return status

    @staticmethod
    def without_target_settings(values):
        return {key: value for key, value in values.items() if key not in _TARGET_SETTINGS}

    def get_settings(self):
        return self.without_target_settings(super().get_settings())

    def describe_settings(self):
        return [entry for entry in super().describe_settings() if entry.get("name") not in _TARGET_SETTINGS]

    @staticmethod
    def _strict_homes(changes):
        if isinstance(changes, dict) and any(changes.get(key) for key in _TARGET_SETTINGS):
            raise ControlError(str(grok.MeasurementPending("target settings", "G-M1", "G-M8")))

    def homes_view(self, configured, found):
        return homes.view([], {}, None, asked=False)

    def plugin_copy(self):
        reason = grok.MeasurementPending("hook integration", "G-M6", "G-M8")
        return {"installed": self.plug.edition.value, "copy": None, "matches": True, "reason": str(reason)}
