# Line Analytics

Local Flask dashboard. Use Python 3.11 or 3.12. Extract the whole ZIP first.

## Run on Windows

Open PowerShell in the folder containing app.py.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5050 and stop the server with Ctrl+C. On macOS or Linux substitute python3 for python and .venv/bin/python for the Windows venv executable. The server listens on loopback only.

The app serves Plotly locally and needs no network after dependencies are installed. For isolated machines use a connected machine with the same OS, architecture and Python version to run
`python -m pip download --only-binary=:all: -r requirements.txt -d wheels`.
Copy wheels to the offline folder and add `--no-index --find-links wheels` to the pip install command.

## Use your production data

1. Start with the bundled synthetic data to check the three tabs.
2. Stop the server and edit config.json. Set "demo" to false. Place your CSV files in result_csv or change each machines entry to a relative path from this folder or an absolute path such as D:/logs/spi.csv. Use forward slashes on Windows.
3. Preserve the desired machine order in the JSON object. Each machine has a unique name, path and numeric stage. Shared stages indicate parallel machines. Existing PnP file assignments match the notebook, including bot_pnp_1_1 reading bot_pnp_2_0_state.csv. Remove unused entries. Demo mode ignores production paths.
4. Restart after JSON changes. Apply filters to reread modified files. Reload the page to refresh the available machines and time bounds. Missing or malformed files are listed and excluded. Check these warnings before interpreting any results.

Each file represents one machine. Supported headers include start_time or start, end_time or end, and state. Optional columns include cycle_id, info and machine_id. For custom headers add a mapping inside the machine entry, for example
`"columns": {"start_time":"start_ts","end_time":"end_ts","state":"status"}`.
Example CSV

```csv
start,end,state,cycle_id,info
2026-08-17 14:05:00,2026-08-17 14:06:00,RUNNING,1,first cycle
2026-08-17 14:06:00,2026-08-17 14:07:00,ERROR,1,timeout
```

Naive timestamps use the line's display_timezone (America/Chicago). Supply UTC or explicit offsets for ambiguous DST timestamps. Choose unambiguous local filter endpoints. Overlapping intervals invalidate a machine. Zero-length intervals are ignored. INSPECTION maps to RUNNING with the raw state retained on hover.

## Analysis

- Start inclusive, end exclusive. The timeline and impact tabs share a window. Rankings use a separate date range, initially all data. For production the initial timeline covers the last hour. Windows up to two hours show exact intervals. Longer windows show the longest-duration state per bucket (including gaps) and time-weighted average machine counts. Short events can disappear from this overview. Zoom to load finer detail. KPIs always use original intervals for the applied window. Use Apply filters after changing the range or machines.
- Drag on either timeline chart to zoom both. Zoom changes display only. Apply a new time range to recompute metrics. Hiding a state in the legend does not change counts.
- Rankings and trends divide summed durations by known observed seconds. Unknown time and gaps are excluded. Idle and other known states mean the three percentages need not total 100. Weeks start Monday. The third shift uses its calendar date. Select machines in the table to chart them.
- Conditional % uses source disruption with known target coverage. The comparison baseline uses jointly observed time outside the selected disruption. Undefined metrics are gray. Click a cell to find candidate events. A pair can show overlap but have no plausible onset match.
- Source and wait filters apply to the matrix and event attribution. Default minimum disruption is 10 seconds, minimum wait 5 seconds, maximum onset lag 300 seconds. Upstream BLOCKED and downstream STARVED waits must begin during the disruption. Same-stage pairs and left-clipped onsets are excluded from attribution. Greatest overlap wins, then smallest lag. Exact ties receive zero credit. Machine-minutes can exceed elapsed minutes. These are candidate links, not proof of cause. Event IDs are window-specific. The detail timeline includes a minute of context on each side.
- Run python -m unittest -v for calculation tests. Backend modules separate configuration, CSV normalization, caching, intervals, trends, concurrency, impact and root attribution. Browser code is in static/js. The demo generator writes only the demo directory.
