# Data flow

daily.py chooses the Karachi day, checks pause state and enqueues from the tagged bank. pipeline.py serializes workers with an OS lock and persists jobs in SQLite WAL. The worker stages one temporary output at a time. creative.py selects tags and timing. production.py samples luminance, crops, composites and decodes. Successful output moves into private state for review.

The loopback dashboard reads job state and metadata and streams MP4 byte ranges. review.py ties a seven-category decision to the decoded file hash. insights.py imports owner CSV snapshots grouped by platform, account, observation window and creative style. There is no uploader. Credentials and media must never be copied into a release archive.
