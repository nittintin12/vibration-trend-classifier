# Vibration Trend Classification and Onset Estimation

Entry for make.fun's bounty `u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08`.

`main.py` (Python 3.13, standard library only) reads one JSON line `{timestamps, values}` per case and writes
`{label, onset_time}`. Labels: `sustained_rise`, `step_stable`, `spike_recovery`, `no_change`,
`insufficient_data`, with the brief's rules A, B and C for short or sparse series.

Pipeline: inactive-floor separation, isolated-glitch removal, a robust noise estimate from successive
differences, a change-point scan limited by the brief's confirmation spans, then a shape test
(spike recovery, continuing rise, persistent step) and an onset walk-back to the first departed reading.

No network, no wall clock, no files outside the repository; two runs on the same input give the same answer.
