# Splunk setup on macOS

Splunk is optional; the offline replay and API work without a Splunk license. Review the official [Docker deployment guide](https://help.splunk.com/en/splunk-enterprise/administer/install-and-upgrade/10.6/install-splunk-enterprise-in-virtual-and-containerized-environments/deploy-and-run-splunk-enterprise-inside-a-docker-container) and [Splunk terms](https://www.splunk.com/en_us/legal.html) first. The commands below require you to accept the license and current terms yourself. Trial/licensing and supported architectures can change.

Start Docker Desktop, from the repository root create the runtime directory, and start the API:

```sh
mkdir -p runtime
docker compose up --build -d
```

On a Mac running zsh, start Splunk after reviewing and accepting its terms. Use a unique local password (not your AWS or work password). The variable prompt avoids typing the password into command history. The password is still visible to the local Docker administrator in container metadata.

```zsh
read -s 'SPLUNK_PASSWORD?Choose a strong local Splunk password: '
echo
export SPLUNK_PASSWORD
docker run -d --name inventory-splunk \
  -p 127.0.0.1:8001:8000 \
  -e SPLUNK_START_ARGS=--accept-license \
  -e SPLUNK_GENERAL_TERMS=--accept-sgt-current-at-splunk-com \
  -e SPLUNK_PASSWORD \
  -v "$PWD/runtime:/lablogs:ro" \
  splunk/splunk:latest
unset SPLUNK_PASSWORD
```

Splunk can take several minutes and requires significant memory. Check `docker logs -f inventory-splunk`; press Ctrl+C to stop following. On Apple Silicon, if the vendor image does not support your architecture, try adding `--platform linux/amd64` before the image name only if Docker Desktop supports emulation, or use a supported Splunk Enterprise installation. If Splunk is too heavy, use a separately installed supported Splunk instance and manually upload the sample. Do not expose Splunk publicly.

1. Open http://localhost:8001 and sign in as **admin**.
2. Create the index `reliability` under **Settings → Indexes**.
3. For live ingestion, add a Files & Directories input monitoring `/lablogs/events.jsonl`. Choose sourcetype `_json` and index `reliability`. Confirm records are parsed one JSON object per event and `_time` matches the timestamp. If necessary customize source type timestamp recognition for ISO 8601.
4. Alternatively upload `data/sample-events.jsonl` using Add Data → Upload, same sourcetype/index. Do not ingest the same events twice. Set the search time picker to All time for recorded events.
5. Run **one search at a time** from `splunk/searches.spl`. Baseline query: `index=reliability sourcetype=_json | spath | search event=request`.
6. In Search & Reporting create a **Classic Dashboard** and use its source editor to paste `splunk/dashboard.xml` (not Dashboard Studio JSON).
7. For a live alert, save search 6 as a scheduled search every minute, trigger when results > 0, and select a local alert action. Generate sustained failures with `python3 -m scripts.run_scenarios --mode dependency --count 180 --rate 2`. Check triggered alerts; scheduling, licensing and ingestion delays can affect the result.
8. Open the dashboard and collect screenshots showing actual local evidence.

Stop Splunk with `docker stop inventory-splunk`; restart with `docker start inventory-splunk`. To remove this disposable container and its internal data, use `docker rm -f inventory-splunk` only if you no longer need it. The API can be stopped independently with `docker compose down`.

The Splunk Docker and dashboard configuration are supplied but have not been executed in the authoring environment. Validate them on your supported installation before describing this as completed hands-on Splunk work.
