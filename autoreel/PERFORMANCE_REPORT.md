# Pilot performance

The Oracle ARM64 pilot used one visible CPU, a 65% CPU quota, 1500 MiB memory limit and nice 15. Twenty sequential render and verification calls accumulated 876.67 s, median 44.10 s, range 24.49 to 76.29 s. These include source probes, adaptive grade, typography, encode, decode and hash. Downloads, retries, setup and local revisions are excluded. This is a workload observation, not a speedup claim. A separate seven-test ARM run took 60.581 s under a 55% quota.

The daily service uses a 55% quota. Monitor actual systemd CPU and memory counters and elapsed time separately. Full batch peak memory, transfer costs and long-term service impact were not established. No paid API or asset purchases were made. Cloud billing has not been audited.

## Daily worker acceptance

On 22 December 2026 the isolated systemd worker generated three private drafts in 164 seconds at 55% CPU quota. systemd reported 90.344 CPU seconds and a 371.8M memory peak. The three file hashes, database backup, authenticated page and 256-byte preview were verified. The next noon Karachi timer was observed. This does not establish unattended reliability across multiple days.
