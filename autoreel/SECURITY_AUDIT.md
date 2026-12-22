# Security review

Dashboard requires HTTP Basic over a private tunnel, CSRF checks and local binding. Credentials are generated on the server. Review validity checks the current file hash. Keep snapshots private. The service account cannot administer the host. The worker is isolated from external networks. Never expose the Python HTTP server directly.

Open risks include single-user authentication, no per-user audit trail, no HTTP login throttling, manual license verification, writable job state, and reliance on trusted local input. No social credentials or platform authorization have been tested. The render storage threshold stops new work and does not purge existing files. Pause affects subsequent jobs. Use systemctl stop autoreel-worker for immediate intervention.
