# Local comparison dashboard

Keep the repository together, including `data/`. From its root run the following command with Python 3.9 or later.

```sh
python3 sandbox.py
```

Open the printed `http://127.0.0.1:…/` URL in a browser. Leave the terminal running and press Control-C to stop. The OS chooses a free port. To request a particular port use `python3 sandbox.py --port 8765`. Use the printed address so the host and origin match. Opening the HTML file directly cannot run the simulation.

The dashboard needs only the Python standard library and a browser. It serves two pages and a read-only catalog. It accepts same-origin JSON at `POST /run` and `POST /squad/run` over IPv4 loopback. It writes no experiment files. Export buttons let the browser save the completed result. No installation, game data, network service or API key is required.

## Squad lab

Open the first link ending in `/squad`. Load two presets or edit each seat. Drag the starting points, change level and imprints, then select a group, swarm, ranged, judgment or boss scenario. HP and attack apply to **each** enemy. Try a new seed range, then export the setup to make your result reproducible. The setup JSON is the `config` object for [agent requests](AGENTS.md).

These scenarios probe [simplified combat](squad.md). They have no campaign wave number. The traces show the first paired seed only. The remaining HP fraction includes unspawned enemies. A trial can have zero active enemies and still be waiting for reinforcements.

## Boss waves

Open the second URL ending in `/` for a fixed, calibrated boss experiment.


The fixed baseline gives Soul Split to two units. The initial candidate removes those two imprints, leaving their slots empty. Both builds use the same eight level 1000 Seraphs, encounter and random seeds. The first comparison runs on page load. Choose a preset or edit the candidate, then select **Run comparison**. The results and exports retain the last completed configuration until the next run finishes.

| Setting | Meaning |
|---|---|
| Boss wave | One of four measured stage 6 encounters, waves 1000 through 1300 in increments of 100 |
| Time limit | Observation horizon from 1 to 1200 seconds. A time cutoff leaves the outcome unknown |
| First seed and Seeds | Starting seed and count of consecutive paired trials. The default uses 53, 54 and 55. Up to 32 pairs per request |
| Proximity | Per-step probability as a percentage that a live soul is close enough for the additional damage term |
| Gap budget | Optional stop after this many cumulative uncontrolled seconds. Zero disables the stress test |
| Imprint holders | How many units receive each rank V imprint. Soul Split and Bash share seven slots. Increasing one past the available space reduces the other |

Select **One split, six stuns** to test a trade between damage and control. With the defaults, the baseline averages 357.50 s and the candidate 362.67 s across three clears each. Mean gaps are 8.23 and 6.13 s respectively. For a longer experiment select wave 1300, first compare at 450 s, then repeat at 1200 s.

## Read and export

- Mean clear time uses cleared runs only. The paired comparison includes only seeds that cleared under both builds. Mean damage dealt is the fraction of initial boss HP removed at the endpoint. Mean control gap is cumulative time after contact without a freeze or stun. Mean time in range counts seconds with a live soul in range.
- Charts show **the first seed only**. Toggle boss HP or cumulative gaps. Point to a time or focus the chart and use arrow keys for half-second steps. Shift plus an arrow moves ten seconds. A line ends when its run stops.
- **Export JSON** includes inputs, both lineups, aggregate metrics, per-seed observations and both half-second trajectories for the first seed. **Export CSV** gives one row per seed and build. CSV `proximity` is a percentage and `hp_fraction` ranges from zero to one. `mean_paired_delta` in JSON is candidate time minus baseline time in seconds.
- The surrogate assumes survival. A gap budget represents a research scenario, and an exposure stop cannot establish defeat. Estimates for alternative allocations need independent checks. See [model assumptions and validation](env.md).
