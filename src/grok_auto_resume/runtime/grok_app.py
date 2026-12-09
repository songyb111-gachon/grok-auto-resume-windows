"""The production watcher, with the Grok target closed until it has Windows evidence."""
from __future__ import annotations

from .. import edition, grok
from ..domain.plug import NULL, Edition, Plug, guard
from .app import App


class _AdvancedPreview(Plug):
    edition = Edition.ADVANCED
    badge = "Advanced"


def preview_plug():
    return _AdvancedPreview() if edition.name() == Edition.ADVANCED else NULL


class GrokApp(App):
    def __init__(self, paths, **kwargs):
        # Use the app's own state for the preview lock. It opens neither target's home.
        super().__init__(paths, codex_home=paths.home, **kwargs)
        self._plug = guard(preview_plug())

    def source(self):
        return grok.read_sessions()

    def backend(self):
        return grok.locate_binary()

    def _compatibility_tick(self):
        # Only a measured Grok registry may supply the engine gate.
        self._engine_state = "unknown"

    def _self_check(self, store, engine, started):
        # The inherited diagnostic enumerates Codex writers. The dashboard reports our gate.
        return None
