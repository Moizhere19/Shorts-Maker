# AutoReel operations

The integrated path is production.py + pipeline.py + dashboard.py + daily.py. Earlier batch/render scripts are retained for reference and compatibility. See MASTER_PLAN.md for the full specification.

## Local prerequisites
Ubuntu Linux, Python 3.10+, FFmpeg with libx264, Pillow and DejaVu fonts:
    sudo apt-get install python3 python3-pil ffmpeg fonts-dejavu-core

Keep application source separate from private runtime data. Avoid cloning the large upstream media library. Use sparse checkout or copy only the autoreel directory. Create a private data directory (mode 700). Copy media.example.json into it, update paths, verified source/license, approval, credits and optional tags (array of mood/theme words). Never commit runtime state, secrets or private assets.

## Run locally
From the directory containing the Python files, adjust data paths:
    python3 pipeline.py --root /path/to/private/state enqueue --quotes quotes.txt --count 3
    python3 pipeline.py --root /path/to/private/state run --media /path/to/private/media.json
    python3 pipeline.py --root /path/to/private/state list
    python3 dashboard.py --root /path/to/private/state --port 9088

Dashboard requires AUTOREEL_DASHBOARD_PASSWORD (16+ characters) set securely in the environment. Username admin. Listens on 127.0.0.1 only. Access through SSH tunneling or private authenticated HTTPS reverse proxy, not direct public HTTP. Pause stops future jobs, not an already-running render. Approval does not publish anything.
Optional Pexels: use --pexels on run/daily and configure PEXELS_API_KEY privately; verify API and licensing restrictions. Use actual footage attribution and the provider link. Source https://www.pexels.com/api/documentation/

## Scheduled job (example, NOT installed)
Run daily.py as a dedicated low-privilege account using a systemd service with WorkingDirectory=/opt/autoreel, EnvironmentFile=/etc/autoreel.env (root-controlled), and an ExecStart such as:
    /usr/bin/python3 /opt/autoreel/daily.py --root /var/lib/autoreel/state --quotes /var/lib/autoreel/quotes.txt --media /var/lib/autoreel/media.json

For systemd timer set OnCalendar=*-*-* 12:00:00 Asia/Karachi, Persistent=true. Adjust paths/account and verify syntax with systemd-analyze calendar before enabling. Use a separate dashboard service on 127.0.0.1:9088. Limit worker CPU/RAM with systemd CPUQuota/MemoryMax after measuring real ARM workload; do not change existing n8n, API or Tailscale configuration. Use private permissions for state and environment file. daily.py backs up SQLite metadata with rolling 14-day history; MP4 and media backups require a separate policy.

## Evidence and limitations
Local mirror checks: all 10 text layouts fit for the test quote; five-second synthetic reel produced H.264/AAC 1080x1920 with full decoding; QA measured peak audio and black-frame duration. Queue test checked exact/punctuation duplicates, per-day idempotency, review state and artifact creation. Dashboard test checked authentication, byte-range preview, CSRF rejection and approval. Tests used local synthetic media on the development environment, not the Oracle ARM instance. Live Pexels search and licensed footage quality are not yet validated. Daily scheduler configuration has not been installed or exercised on production. The starter quote file is finite, not live trend research or model generation. No social accounts have been authorized or posts published. No paid service has been configured.
