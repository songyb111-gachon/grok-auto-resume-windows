# Privacy

The Windows preview stores settings, recovery records and logs in its own product home. The watcher has no telemetry. The Dashboard can export a redacted diagnostics bundle to a location of your choice. Review the bundle before sharing it. The app does not upload diagnostics.

The preview does not read Grok Build session files, query live usage, install a hook or send continuation messages. The recovery watcher makes no target network request.

## Third parties

User-initiated update checks and the version picker read this project's GitHub release feed. Once the project has published a release, the installer can download the selected archive from GitHub.

The planned usage query will run through Grok Build only after a live measurement passes. The recovery design restricts any future send to included subscription usage and excludes API keys and prepaid or on-demand credits. The app does not need credential values to make that decision.
