# Project updates

## Express and paid priority experiments

- Added a periodic summit-only cabin rule and a Base-only priority lane with a per-cabin limit.
- Added matched busy-day sweeps and notebook figures for queue trade-offs and hypothetical add-on revenue.

## Songhua Lake junction routing

- Added a schematic and route graph extracted from mapped A-zone lines.
- Added optional seeded branch selection at each junction and counts of completed summit returns.

## Boarding policy experiments

- Added fixed and dynamic seat reservation with shared skier-level random draws.
- Added matched-day comparisons, queue-sensitive route choice, and simplified slope occupancy metrics.

## Cabin comfort baseline

- Added configurable cabin-load probabilities based on queue pressure.
- Added a presentation cell describing the scenario assumptions and a seeded comparison against filling available seats.

## Songhua Lake baseline calibration

- Based nominal headway and total ride time on published Gondola A specifications.
- Separated closing time from the new-visitor cutoff and added weekday and busy-day scenarios to the Notebook.

## Gondola A baseline

- Added a seeded single-day simulation with through riders, middle-station unloading and boarding, and repeat ski loops.
- Added a notebook queue chart and documented the baseline assumptions.

## Skier demand presets

- Added a command that estimates skier skill mix from classified downhill trail lengths in OpenSkiData.
- Added a Songhua Lake example with configurable daily attendance and an assumed hourly arrival profile.

## Repository organization

- Made the project README, Python package, and sample layouts accessible from the repository root.
- Added instructions for obtaining the full worldwide OpenSkiData GeoJSON files.
- Replaced the inherited ignore template with rules for Python caches and local data.

## Resort maps

- Added optional SVG export for stations, lift segments, and downhill trails.

## Project structure

- Moved the layout model and console interface into separate package modules.
- Added a package command while preserving the original script command.

## Initial resort layout prototype

- Added a README with the project goal and instructions for running the prototype.
- Added Python classes for resort layouts, trails, and lifts.
- Added two JSON layouts: one with a three-station lift and another with an additional express lift from the base to the summit.
- Added a console command that loads and displays either layout. Verified that the loader rejects a lift that refers to an undefined station.

The prototype models the resort layout. Skier arrivals, lift queues, and Monte Carlo experiments are planned for later updates.
