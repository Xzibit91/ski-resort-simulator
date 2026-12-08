# A Configurable Ski Resort Simulator: How Lift Layout and Boarding Rules Affect Wait Times

Juncheng Wu (Xzibit91) | IS 597 Type II Project

This project explores how ski lift layouts and boarding rules affect lift queues and trail crowding. The first scenario comes from my experience skiing at a resort where the lift stops halfway up the mountain. When many riders from the base stay on until the summit, few seats are available at the middle station.

## Songhua Lake case study

![Contour map of Songhua Lake Ski Resort showing the slopes and all three Gondola A stations](examples/songhua-terrain.png)

*Orange marks Gondola A. Its middle station is where skiers can board for the summit if there are seats left after passengers get off.*

## Simulated queues at Gondola A

![Step chart showing how the base and middle station queues change throughout one simulated day](examples/gondola-a-baseline-queues.png)

*One simulated weekday with 1,000 skiers entering the Gondola A model, a 12-second headway, and the cabin comfort rule. This is model output under those assumptions.*

See the [presentation notebook](Ski_Resort_Presentation.ipynb) for the assumptions, code, and comparison with the fill-available-seats rule.

## Run the layout prototype

Use Python 3.10 or newer from this directory.

```sh
python3 -m ski_resort_simulator configs/three_station.json
python3 -m ski_resort_simulator configs/with_express.json
```

The first layout has one lift with three stops. The second adds a separate two-stop express lift. Both use the same program. To try another layout, copy a JSON file and edit its stations, trail endpoints, and lift stop lists. The loader checks that all connections refer to defined stations.

## Draw a resort map

```sh
python3 -m ski_resort_simulator configs/with_express.json --map resort-map.svg
open resort-map.svg
```

The SVG shows the configured network. Blue arrows are lifts, and green arrows are downhill trails. Station positions follow the order in the JSON file. The diagram is schematic and does not show geographic distances.

## Project structure

- `ski_resort_simulator/layout.py` defines the resort, lifts, and trails and validates layout files.
- `ski_resort_simulator/cli.py` handles console input and output.
- `configs/` contains the example layouts.
- `resort.py` preserves the original console command.

## Project status

The console prototype loads, validates, and displays resort layouts. It currently reports the network structure.

The Gondola A baseline simulates skier arrivals, boarding, and skiing events. The next milestone is to compare baseline, fixed, and dynamic seat reservation across repeated days. I will measure station wait times, seat utilization, and trail crowding across layouts. The console menu will let users edit and save layouts.

## OpenSkiData downloads

The sample layouts in `configs/` run without external data. To obtain the full worldwide dataset, open the [official OpenSkiData downloads page](https://openskidata.org/#downloads) and download all four files from the **GeoJSON** column.

| Dataset | Save as |
| --- | --- |
| Ski areas | `data/geojson/ski_areas.geojson` |
| Runs | `data/geojson/runs.geojson` |
| Lifts | `data/geojson/lifts.geojson` |
| Spots | `data/geojson/spots.geojson` |

Create `data/geojson/` if needed and decompress any files that arrive compressed. The worldwide files are stored locally and excluded from Git. The current prototype reads the bundled layout JSON files. Importing OpenSkiData into the simulator is planned.

See [data sources and attribution](data/README.md).

## Generate a default demand preset

See the [Songhua Lake example](configs/demand/songhua_lake.json) for a ready-made preset. After downloading the runs GeoJSON, regenerate it with:

```sh
python3 -m ski_resort_simulator.presets "松花湖滑雪场, Songhua Lake Ski Resort" --visitors 1000 --output demand.json
```

The command uses the exact resort name in OpenSkiData. It totals the horizontal
length of classified downhill line features by difficulty and uses those shares
as a provisional skier skill mix. Unknown difficulties are reported separately.
Polygon-only terrain is excluded. Daily attendance and hourly arrival
weights are scenario assumptions, not observed visitor data. The generated JSON can be supplied to the baseline with `--demand`.

## Run the Gondola A baseline

```sh
python3 -m ski_resort_simulator.baseline --seed 597
python3 -m unittest discover -s tests
```

The baseline runs one simulated operating day. The [A line specification](https://www.skiresort.com/en/ski-resort/lake-songhua-resort/ski-lifts/l102575/)
lists eight seats, nominal capacity of 2,400 riders/hour, and an approximate
9:10 end-to-end trip. At full load this implies a 12-second headway. The
5:00 + 4:10 split is an assumption, as are route choices and run limits.
The Notebook also compares a 30-second effective headway.

The weekday input uses 4,000 resort skiers and the busy-day scenario uses 7,000,
the midpoints of the [reported daily ranges](https://zjnews.zjol.com.cn/yc/qmt/202412/t20241228_30739636.shtml).
An assumed 25% first join the A base queue. The hourly arrival profiles are
assumptions. The model uses the [listed day session](https://www.klook.com/zh-CN/activity/253057-lake-songhua-ski-resort/)
of 08:30–16:00 with entry until 15:30 as a scenario, not an A-line timetable.
The cutoff applies to new visitors only.
 The model unloads at Middle before filling available
seats. Each station reports waits for riders who boarded and the number still
queued at closing. Trips still underway at closing do not count as completed runs.
The presentation notebook uses Matplotlib for its queue chart.

The default `comfort_profile` sets probabilities for target loads of 6, 7,
and 8 riders as estimated waits rise. At each stop, existing riders stay
onboard, while new boarding is limited by the target and physical capacity.
Set `comfort_profile` to `null` to recover the fill-all-available-seats control.
The comfort probabilities are assumptions. Empty seats associated with the
rule are counted only when people are waiting.

## Estimate downhill trail flow

Run `python3 -m ski_resort_simulator.trail_flow configs/flow/example.json`
to try a schematic network with a fork and a merge. The same command accepts
another resort's network without changes to the Python code.

Each scenario lists node IDs, directed trail segments with difficulty, terminal
return nodes, entry counts by skill, and each skill's preference weights.
Missing or zero weights exclude a trail. At each junction, the model normalizes
the eligible weights and distributes expected visits. Merges add incoming flow.
Output includes visits per node and skill, visits per trail, and the shares
of starting trips reaching each terminal. A returning trip is counted once.
Skiers without an eligible onward trail are reported as blocked.

These are expected trip counts, which can be fractional. The example uses
illustrative geometry and preferences. Real networks need verified junctions,
directions, and station access before using the resulting shares in the queue
simulation. To model a choice to stop at Middle or continue to Base, use a
junction near Middle with a branch to a distinct Middle queue terminal.
