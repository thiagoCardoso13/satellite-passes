# Satellite passes: plan

Predicts when satellites pass over a place (default: Elche, Spain) from public orbital data, and shows the passes on
a web page. The point is predictions whose accuracy is measured, not just displayed.

## Scope

- Orbital data from CelesTrak in OMM (JSON) format, not TLE: the 5-digit catalogue number of TLE is running out.
- Cached on disk and refreshed at most every 2 hours; the age of the data is always shown.
- Propagation with `sgp4`; own code for frame conversion, look angles, pass search (rise, culmination, set) and
  visibility (satellite sunlit while the observer is in darkness).
- FastAPI: list satellites, passes for a location and time window, ground track.
- Web page: next passes table, sky plot (azimuth/elevation), ground track map, any location.
- A short list of satellites (ISS, Tiangong, Hubble, some Earth observation ones).

Out of scope: accounts, notifications, orbit determination, manoeuvre prediction.

## Accuracy

- Own results compared with Skyfield (independent reference) over many satellites, places and dates; the error in
  rise/set time and maximum elevation is published in the README and enforced in tests.
- A second experiment: how much a prediction drifts as the orbital data gets older.

## Stack

Python 3.12, sgp4, FastAPI, plain TypeScript or JavaScript frontend, pytest, ruff, Docker, GitHub Actions.
No database. Everything free; demo on Render.

## Milestones

1. Data: OMM fetch, cache, offline fixtures.
2. Geometry: frames and look angles, tests against reference values.
3. Pass search and visibility.
4. Validation against Skyfield and the data-age experiment.
5. API.
6. Web page.
7. Docker, CI, README, GIF.
8. Deploy, portfolio card, LinkedIn entry, post, agenda, Obsidian, memory.
