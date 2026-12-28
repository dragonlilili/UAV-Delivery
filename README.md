# UAV-Delivery

UAV-Delivery pairs 3D flight trajectories and battery measurements with payload and weather data from real-world delivery missions.

**This repository provides a 20% sample of the dataset**, with 84,697 telemetry records from 294 complete missions flown by three UAVs. The sample preserves the original mission splits and observation times.


## Dataset files

```text
data/
  trajectories.csv
  missions.csv
splits/
  train.txt
  val.txt
  test.txt
preprocess.py
requirements.txt
```

Use `mission_id` to link the two CSV files. Each split file lists one mission ID per line.

## Data fields

### trajectories.csv

Each row represents one observation. Time and position are relative to the first observation of the mission.

| Field | Description |
|---|---|
| `mission_id`, `time_s` | Mission ID and elapsed time (s) |
| `x_m`, `y_m`, `z_m` | East, north and upward displacement (m) |
| `ground_speed_mps`, `vertical_speed_mps` | Ground speed and signed vertical speed (m/s) |
| `course_deg` | Heading clockwise from north (°) |
| `soc_pct`, `voltage_v`, `current_a` | Battery state of charge (%), voltage (V) and current (A) |
| `flight_status` | Recorded flight phase |

### missions.csv

Each row describes one delivery mission.

| Field | Description |
|---|---|
| `mission_id`, `uav_id` | Mission and aircraft IDs |
| `payload_kg`, `package_count` | Payload mass (kg) and number of packages |
| `wind_speed_mps`, `wind_direction_deg` | Recorded wind speed (m/s) and direction (°) |
| `temperature_c`, `humidity_pct` | Air temperature (°C) and relative humidity (%) |
| `duration_s`, `distance_m` | Elapsed time between the first and last observations (s) and recorded flight distance (m) |

## Quick start

To resample the trajectories at 1 Hz, run these commands from the repository root with Python 3.10 or later.

```bash
python -m pip install -r requirements.txt
python preprocess.py
```

The script saves the result to `data/trajectories_1hz.csv`.

## Request the full dataset

The full dataset contains **423,486 records from 1,471 missions**. To request access, email [lizlong7@mail.sysu.edu.cn](mailto:lizlong7@mail.sysu.edu.cn) with your name, affiliation and a brief description of your intended use. Requests are reviewed individually. Access to the full dataset requires approval.
