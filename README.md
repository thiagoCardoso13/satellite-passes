# Satellite passes

[![CI](https://github.com/thiagoCardoso13/satellite-passes/actions/workflows/ci.yml/badge.svg)](https://github.com/thiagoCardoso13/satellite-passes/actions/workflows/ci.yml)

When will the ISS (or Hubble, or Tiangong) fly over you, where should you look, and will you see it?
Predictions from public CelesTrak data, with **measured accuracy**.

**[Live demo](https://satellite-passes.onrender.com)** (free instance: the first load can take about a minute.)

![Demo](docs/demo.gif)

## Accuracy

The propagation uses the standard `sgp4` library. Frame conversion, look angles, pass search and Earth shadow are
written here, and compared with [Skyfield](https://rhodesmill.org/skyfield/) as an independent reference
(171 satellites, 4 places, 3 days):

- **8913 passes matched, 0 missed, 0 extra** (grazing passes within 0.05° of the threshold not counted)
- rise and set time: median difference 0.02 s, worst 0.49 s
- maximum elevation: worst difference 0.06°

The bigger error is the age of the orbital data. ISS elements compared with NASA's published ephemeris:

| Days after epoch | 0 to 1 | 2 to 3 | 5 to 6 | 7 to 8 | 10 to 11 |
|---|---|---|---|---|---|
| Position error | 14 km | 34 km | 83 km | 131 km | 225 km |
| Pass timing | 2 s | 4 s | 11 s | 17 s | 29 s |

One satellite and one set of elements, so read it as an order of magnitude. Full tables:
[docs/ACCURACY.md](docs/ACCURACY.md). Regenerate with `python scripts/validate.py`.

## How it works

- **Data**: OMM (JSON) rather than TLE, whose 5-digit catalogue number is running out. Cached and refreshed at
  most every 2 hours; if CelesTrak is unreachable, the last copy (or a bundled snapshot) is used and the page shows
  how old the data is. CelesTrak does not answer the demo's host, so a scheduled workflow copies the data to the
  `data` branch, which the app uses as a second source.
- **Search**: elevation sampled every 30 s to find peaks, then golden-section search for the highest point and
  bisection for rise and set.
- **Visible**: the satellite is in sunlight while the Sun is more than 6° below your horizon.

Limitations: no atmospheric refraction, cylindrical Earth shadow, UT1 taken as UTC, no brightness estimate.

## Run

```bash
docker build -t satpass . && docker run -p 8000:8000 satpass
```

Or locally with Python 3.12+:

```bash
pip install -e ".[dev]" && pytest && uvicorn --factory satpass.api:create_app
```

API docs at `/docs`. For example `/api/passes?norad_id=25544&lat=38.27&lon=-0.70&visible_only=true`.

## Data

Orbital elements: [CelesTrak](https://celestrak.org). ISS ephemeris: NASA/JSC. Map: OpenStreetMap contributors.
MIT licence.
