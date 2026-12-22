# Validation on 2026-12-21

Base 6c02108 failed both test imports on Windows Python 3.14.4 (fcntl). After portability and integrity fixes, six tests passed in 17.858 seconds. After closing HTTP errors and adding a legacy migration test, seven passed in 13.817 seconds with py -X utf8 -m unittest discover -v. Includes a synthetic full render, decode, ten layout bounds, selection, daily duplicates, adaptive grading, HTTP auth, CSRF and review rejection for changed files. Migration test uses an injected inspector. No real footage, music, ARM, account, range, concurrency or audience test. Earlier speedup has not been replicated.

## Real-media pilot
Twenty private drafts were rendered on ARM. Full audio and sampled one-second frames were examined. Six were revised locally (01, 03, 08, 13, 17, 18). Final batch duration 161 seconds. All twenty local MP4 hashes matched metadata and all passed a fresh full decode with no QA warnings. No continuous phone playback, audience evaluation or signed human approval. The player and per-reel credits ship separately. The updated Windows suite ran nine tests in 15.192 seconds, including backup restore and owner export validation.

## Editorial supply and stream timing

Ten local tests passed in 31.042 s. A fresh database accepted 30 groups of three distinct lines, rejected same-day repeats and stopped at exhaustion. This simulates enqueue operations only. Rendering now resets stream timestamps and verification checks exact video frame count and a maximum 20 ms difference between stream start times.
