# UAV-Delivery

UAV-Delivery contains 423,486 telemetry observations from 1,471 delivery missions flown by three UAVs. The five data files preserve irregular observation times, physical units and a fixed mission-level split. The included Python script builds an offline 1 Hz table on your machine.

## Getting started

Download **UAV-Delivery-v0.1.0.zip** from the repository's Releases section and extract it. Select the named asset, since GitHub's automatic source archives contain only the repository files. Use Python 3.10 or newer. From the extracted directory, run

~~~bash
python -m pip install -r requirements.txt
python preprocess.py
~~~

The script writes `data/trajectories_1hz.csv` with 580,422 rows. Use `python preprocess.py --force` to regenerate it. Pass `--root PATH` for a separate directory containing data and splits or `--output PATH` for a different output CSV. The script works offline once the dependencies are installed.

~~~text
data/
  trajectories.csv
  missions.csv
splits/
  train.txt
  val.txt
  test.txt
preprocess.py
requirements.txt
README.md
~~~

## Mission splits

Each text file contains one mission ID per line, without a header. The same ID links both CSVs and the generated table. Missions do not overlap across partitions. Aircraft and routes can recur.

| Split | Missions | Recorded points | 1 Hz points | Possible 10+30 windows |
|---|---:|---:|---:|---:|
| Train | 1,031 | 296,014 | 405,647 | 365,438 |
| Validation | 221 | 64,212 | 88,174 | 79,555 |
| Test | 219 | 63,260 | 86,601 | 78,060 |
| Total | 1,471 | 423,486 | 580,422 | 523,053 |

To select training data from the generated file, run this example from the same directory.

~~~python
from pathlib import Path
import pandas as pd

ids = Path("splits/train.txt").read_text().splitlines()
points = pd.read_csv("data/trajectories_1hz.csv")
missions = pd.read_csv("data/missions.csv")
train = points.loc[points.mission_id.isin(ids)]
print(len(train), train.mission_id.nunique())  # 405647 1031
~~~

## Recorded fields

The key of trajectories.csv is the pair of mission_id and time_s. The mission identifier is a pseudonym. Geographic coordinates, calendar timestamps, order numbers and original aircraft identifiers are omitted.

| Trajectory field | Definition |
|---|---|
| mission_id, time_s | Mission code and integer seconds since its first record |
| x_m, y_m, z_m | East, north and up displacement in metres from the mission's first recorded position |
| ground_speed_mps, vertical_speed_mps | Ground speed and signed vertical speed in metres per second |
| course_deg | Heading in degrees clockwise from north |
| soc_pct, voltage_v, current_a | Battery state of charge in percent, voltage in volts and current in amperes |
| flight_status | Recorded phase label, excluded from the HOCSS-Traj model inputs |

| Mission field | Definition |
|---|---|
| mission_id, uav_id | Mission code and aircraft code |
| payload_kg, package_count | Payload mass in kilograms and item count |
| wind_speed_mps, wind_direction_deg | Mission-level recorded wind speed in metres per second and direction in degrees |
| temperature_c, humidity_pct | Mission-level temperature in degrees Celsius and relative humidity in percent |
| duration_s, distance_m | Time from first to last recorded point in seconds and logged mission distance in metres |

The 758 missions with zero recorded wind speed may include default readings. The source does not establish whether those readings represent calm air. Duration and distance are post-flight summaries. Exclude them from forecasting inputs.

## How the 1 Hz table is built

- Process each mission separately from second zero through the last observation. Linearly interpolate the local positions, speed, course and battery channels in time. Carry the latest phase label forward. Retain physical units.
- Set `observed` to 1 at source timestamps and 0 at all 156,936 inserted seconds. Set `course_imputed` to 1 at inserted seconds and at the 40 source timestamps whose heading was treated as missing under the legacy 99.9 degree convention. The original CSV keeps the reported course. That value could be a genuine heading.
- Use the sine and cosine of course to resolve ground speed into east and north components. Vertical velocity uses the measured vertical speed. Add vx_mps, vy_mps, vz_mps, ax_mps2, ay_mps2, az_mps2, course_sin, course_cos and turn_rate_radps. Differences use one-second steps and angular differences wrap at ±π. The first step reuses the first available difference. The legacy interpolation of headings in degrees may distort crossings near north.
- No normalization, future labels or precomputed training windows are added. For the example window counts, slide by one second within each mission, using ten history positions and thirty future positions. Subtract the last history position from all positions within that window. Fit any normalization on training data only.

## Reproducibility and limitations

The historical research pipeline interpolated geographic coordinates before projection. This release interpolates the supplied local coordinates. Historical and regenerated tables share the mission split, timestamps, observation masks and window counts. On the inserted seconds the mean 3D position difference is 0.176 m and the maximum is 0.727 m. The regenerated table preserves all supplied measured coordinates. Report the preprocessing version when comparing model scores. Exact reproduction of historical model scores has not been established for this table.

Interpolation is performed on a complete mission and may use subsequent measurements. In particular, 21,270 test windows have an interpolated forecast origin. For online prediction, preprocess only data available by the forecast origin and evaluate against measured targets where possible.

## Access and reuse

Local trajectories can retain distinctive route geometry. Access and redistribution are subject to approval by the data provider. No public reuse license is granted by this review version.
