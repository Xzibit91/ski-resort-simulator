# Configurable Ski Resort Simulator

Juncheng Wu (Xzibit91) | IS 597 Type II Project

This project explores how ski lift layouts and boarding rules affect lift queues and trail crowding. The first scenario comes from my experience skiing at a resort where the lift stops halfway up the mountain. When many riders from the base stay on until the summit, few seats are available at the middle station.

## Run the layout prototype

Use Python 3.10 or newer from this directory.

```sh
python3 -m ski_resort_simulator configs/three_station.json
python3 -m ski_resort_simulator configs/with_express.json
```

The first layout has one lift with three stops. The second adds a separate two-stop express lift. Both use the same program. To try another layout, copy a JSON file and edit its stations, trail endpoints, and lift stop lists. The loader checks that all connections refer to defined stations.

## Project structure

- `ski_resort_simulator/layout.py` defines the resort, lifts, and trails and validates layout files.
- `ski_resort_simulator/cli.py` handles console input and output.
- `configs/` contains the example layouts.
- `resort.py` preserves the original console command.

## Project status

The console prototype loads, validates, and displays resort layouts. It currently reports the network structure.

The next milestone is to simulate skier arrivals, lift boarding, and skiing events. After that, I plan to add repeated simulations that compare baseline, fixed, and dynamic seat reservation. I will measure station wait times, seat utilization, and trail crowding across layouts. The console menu will let users edit and save layouts.
