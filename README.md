# A Configurable Ski Resort Simulator

Juncheng Wu (Xzibit91) | IS 597 Type II Project

I like skiing at Songhua Lake, where Gondola A has stops at the base, halfway up, and at the summit. When a cabin leaves the base nearly full and most people stay on until the summit, it can be hard to get on at the middle station. I wanted to see if changing who boards each cabin could help.

![Contour map of Songhua Lake and the three Gondola A stations](examples/songhua-terrain.png)

*Gondola A is marked in orange.*

<img src="examples/ski-lift-queue.jpg" width="420" alt="Skiers and snowboarders lining up for a chairlift">

*Chairlift queue at Mount Kosciuszko, Australia.* [Photo by U3219905](https://commons.wikimedia.org/wiki/File:Snowboarders_and_Skiers_waiting_to_board_the_chair_lift.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## What I found

I used a Monte Carlo simulation to compare seat reservations at Middle, cabins that skip Middle, and paid priority at Base. Each experiment uses a 12-second cabin interval and compares policies on the same simulated days.

- **Seat reservations.** With no seats reserved, Middle P95 was 1.6 minutes in the morning-weighted case and 3.2 minutes during the opening surge. Holding three seats saved a few seconds at Middle and increased waiting at Base.
- **Express cabins.** Every schedule I tested increased average waiting. Each cabin that skips Middle takes away a chance to board there.
- **Paid priority.** With 3,500 initial A-line riders in the stress test, the ¥150 add-on saved buyers about 37 seconds in their first queue before 09:30 and added about 6 seconds for regular riders. The ¥60 add-on barely changed first-queue waits.

![Base and Middle queues on one simulated weekday](examples/gondola-a-baseline-queues.png)

*Example weekday with 1,000 skiers entering the Gondola A model.*

## Run it

Open [Ski_Resort_Presentation.ipynb](Ski_Resort_Presentation.ipynb) from the repository root and choose **Run All**. Use Python 3.10 or newer with Jupyter and Matplotlib. The notebook uses the bundled files and samples new days on each run.

You can also run the experiments from the terminal.

```sh
python3 -m ski_resort_simulator.baseline
python3 -m ski_resort_simulator.experiments --days 12 --output policy-results.json
python3 -m ski_resort_simulator.alternatives --days 6 --output alternative-results.json
python3 -m unittest discover -s tests
```

Use `--seed ROOT_SEED` to replay an experiment.

## Try another resort

Copy a JSON file in `configs/` and edit its stations, trail endpoints, and lift stops. To preview a layout or try the trail junction model, run:

```sh
python3 -m ski_resort_simulator configs/three_station.json
python3 -m ski_resort_simulator configs/with_express.json
python3 -m ski_resort_simulator configs/with_express.json --map resort-map.svg
open resort-map.svg
python3 -m ski_resort_simulator.trail_flow configs/flow/example.json
python3 -m ski_resort_simulator.baseline --route-network configs/flow/songhua_a.json
```

The [Gondola A route map](examples/songhua-a-route-network.png) shows the junctions and estimated station connections. At each junction, a skier chooses among routes that match their skill. The policy experiments use a simpler upper and lower trail model.

## Data and assumptions

The 12-second interval comes from the published capacity of 2,400 riders per hour and eight seats per cabin. I used reported resort attendance to set demand scenarios. The share of skiers taking A, the hourly arrival patterns, and willingness to pay are model assumptions. The 2,500- and 3,500-rider cases are stress tests. [Lift specs](https://www.skiresort.com/en/ski-resort/lake-songhua-resort/ski-lifts/l102575/) · [Attendance report](https://zjnews.zjol.com.cn/yc/qmt/202412/t20241228_30739636.shtml) · [Day-session listing](https://www.klook.com/zh-CN/activity/253057-lake-songhua-ski-resort/)

To rebuild the [Songhua Lake demand preset](configs/demand/songhua_lake.json), download the worldwide GeoJSON files and unpack them under `data/geojson/` as `ski_areas.geojson`, `runs.geojson`, `lifts.geojson`, and `spots.geojson`. The preset uses the share of mapped trail length at each difficulty to estimate skier skill levels. [OpenSkiData downloads](https://openskidata.org/#downloads) · [Data attribution](data/README.md)

```sh
python3 -m ski_resort_simulator.presets "松花湖滑雪场, Songhua Lake Ski Resort" --visitors 1000 --output demand.json
```
