# Vibration Trend Classification and Onset Estimation

Entry for make.fun's bounty `u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08`.

`main.py` (Python 3.13, standard library only) reads one JSON line `{timestamps, values}` per case and writes
`{label, onset_time}`. Labels: `sustained_rise`, `step_stable`, `spike_recovery`, `no_change`,
`insufficient_data`, with the brief's rules A/B/C for short or sparse series.

Pipeline: floor/inactive separation, isolated-glitch removal, robust noise estimate (MAD of successive
differences), change-point scan with the brief's confirmation spans, then a shape test (spike recovery,
continuing rise, stable step) and an onset walk-back to the first departed reading.

No network, no files outside the repository, deterministic.
