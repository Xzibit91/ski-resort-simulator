# Project updates

## Project structure

- Moved the layout model and console interface into separate package modules.
- Added a package command while preserving the original script command.

## Initial resort layout prototype

- Added a README with the project goal and instructions for running the prototype.
- Added Python classes for resort layouts, trails, and lifts.
- Added two JSON layouts: one with a three-station lift and another with an additional express lift from the base to the summit.
- Added a console command that loads and displays either layout. Verified that the loader rejects a lift that refers to an undefined station.

The prototype models the resort layout. Skier arrivals, lift queues, and Monte Carlo experiments are planned for later updates.
