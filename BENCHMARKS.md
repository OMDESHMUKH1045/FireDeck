# Benchmarks

| Version | Workload | Duration | Desktop RSS | CPU of one core |
|---|---|---:|---:|---:|
| 0.1.0 | Connected dashboard, four-second polling | 10 s | 113.6 MiB | 1.8% |
| 0.2.0 | Connected dashboard and SQLite persistence, no log streaming or mirroring | 30 s | 122.3 MiB | 2.43% |

These are short process measurements on the Nobara Linux development laptop, not sustained averages or guarantees. The 0.2.0 sample is stored as structured data in `benchmarks/desktop-0.2.0.json`. A previous momentary device reading and 0.1.0 result remain in `benchmarks/desktop-baseline.json`. Fire TV RAM, CPU and storage readings vary with current workloads.

The provisional idle CPU target is under 2%. The 0.2.0 short sample exceeded it; profile longer runs before tuning. No claim is made that FireDeck improves BitChord playback or Fire OS performance.
