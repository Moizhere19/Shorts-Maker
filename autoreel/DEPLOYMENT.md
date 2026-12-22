# Private deployment

Use a dedicated non-login autoreel user, root-owned source in /opt/autoreel/app, isolated Python environment in /opt/autoreel/env and private /var/lib/autoreel/state. Use the service definitions in deploy. Install a root-only /etc/autoreel/dashboard.env with a randomly generated AUTOREEL_DASHBOARD_PASSWORD. Keep the manifest at /var/lib/autoreel/media.json with read-only library access. Never include credentials in a repository or URL.

Verify units with systemd-analyze verify. Start autoreel-review, then test autoreel-worker once before enabling autoreel-worker.timer. The timer runs at noon Asia/Karachi. To change count, set AUTOREEL_COUNT in /etc/autoreel/worker.env. Use a timer drop-in to change the schedule. The worker has no external network access. Use an SSH local forward from 127.0.0.1:9197 to 127.0.0.1:9197 and sign in as admin. No public listener is needed.

For rollback stop the AutoReel timer and worker, stop the review service, preserve the current DB and restore the saved app directory. Verify schema compatibility before restoring a DB snapshot. Restart only AutoReel. Never restart unrelated workloads.
