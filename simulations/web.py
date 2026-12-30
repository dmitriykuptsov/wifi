"""Local web interface to the saturated, frozen-counter simulation."""

import argparse
import json
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import randbits
from urllib.parse import urlsplit

from backoff import PROTOCOLS, simulate
from run_frozen import CHECK_EVENTS, COUNTS, WARMUP, solve

WEB = Path(__file__).with_name("web")
ASSETS = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/wifi.svg": ("wifi.svg", "image/svg+xml"),
}
OPTIONS = ("standard", *PROTOCOLS, "fixed")


@lru_cache(maxsize=1)
def standard_rates():
    return {n: solve((n, "standard"))[0] for n in COUNTS}


@lru_cache(maxsize=len(COUNTS) * len(OPTIONS))
def optimum(nodes, protocol):
    """Cache only the deterministic grid search, never the countdown trial."""
    if protocol == "standard":
        # DCF has no free parameter. Plot the saturation rate by node count,
        # keeping both the trial and the prediction at the requested count.
        rates = standard_rates()
        return rates[nodes], [(n, rate["mbps"]) for n, rate in rates.items()]
    parameter = "width" if protocol == "fixed" else "r"
    rows = solve((nodes, protocol))
    peak = max(rows, key=lambda row: row["mbps"])
    curve = [(row[parameter], row["mbps"]) for row in rows]
    return peak, curve


def run_simulation(nodes, protocol, *, seed=None):
    if type(nodes) is not int or nodes not in COUNTS:
        raise ValueError(
            f"Choose a whole number of nodes from {min(COUNTS)} to {max(COUNTS)}."
        )
    if protocol not in OPTIONS:
        raise ValueError("Choose a supported backoff protocol.")

    peak, curve = optimum(nodes, protocol)
    if seed is None:
        seed = randbits(32)
    counts = simulate(
        nodes,
        protocol,
        peak.get("r", 1.0),
        fixed_width=peak.get("width"),
        events=CHECK_EVENTS,
        warmup=WARMUP,
        seed=seed,
    )
    # simulate() stops after a fixed number of busy slots. Condition the
    # model's global-slot probabilities on a busy slot for the same exposure.
    busy = peak["p_success"] + peak["p_collision_slot"]
    theoretical_probability = peak["p_collision_slot"] / busy
    return dict(
        protocol=protocol,
        nodes=nodes,
        seed=seed,
        warmup=WARMUP,
        busy_slots=CHECK_EVENTS,
        idle_slots=counts.idle,
        successes=counts.successes,
        station_successes=counts.station_successes,
        theoretical_collision_probability=theoretical_probability,
        simulated_collision_probability=counts.collisions / CHECK_EVENTS,
        expected_collisions=CHECK_EVENTS * theoretical_probability,
        collisions=counts.collisions,
        factor=peak.get("r"),
        width=peak.get("width"),
        peak_mbps=peak["mbps"],
        simulated_mbps=counts.metrics()["mbps"],
        curve=curve,
    )


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, data):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status, data):
        self.respond(status, "application/json", json.dumps(data).encode())

    def do_GET(self):
        asset = ASSETS.get(urlsplit(self.path).path)
        if asset is None:
            self.send_error(404)
            return
        filename, content_type = asset
        self.respond(200, content_type, (WEB / filename).read_bytes())

    def do_POST(self):
        if self.path != "/api/simulate":
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Expected a JSON request."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1024:
                raise ValueError
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict) or data.keys() != {"nodes", "protocol"}:
                raise ValueError
        except (ValueError, RecursionError):
            self.send_json(400, {"error": "Send only nodes and protocol as JSON."})
            return
        try:
            result = run_simulation(data["nodes"], data["protocol"])
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
            return
        except ArithmeticError:
            self.send_json(
                500, {"error": "The model could not solve this configuration."}
            )
            return
        self.send_json(200, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"WiFi Lab running at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
