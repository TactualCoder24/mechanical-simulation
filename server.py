"""
server.py — HTML form front end for the vehicle dynamics simulator.

The browser posts the form values to /api/simulate as JSON, this module runs
the same physics engine used by analysis.py and app.py, and returns the time
histories, sweeps and summary metrics for the page to plot.

Local:   python server.py            -> http://localhost:5000
Hosted:  gunicorn server:app         (Render, Railway, Fly, PythonAnywhere)
"""

from __future__ import annotations

import numpy as np
from flask import Flask, jsonify, render_template, request

from glossary import GLOSSARY, entry
from vehicle_dynamics import (
    Vehicle, Road, SURFACES, G,
    simulate_braking, simulate_acceleration, sweep, bias_study, best_bias,
    ideal_brake_bias, summary_table, top_speed,
)

app = Flask(__name__)
app.json.sort_keys = False   # keep the column order set in Python

# Fields the form may send, with their type and clamped range.
FIELD_SPEC = {
    # vehicle
    "mass":                (float, 500, 5000),
    "cd":                  (float, 0.15, 0.90),
    "frontal_area":        (float, 1.0, 6.0),
    "crr":                 (float, 0.004, 0.050),
    "wheelbase":           (float, 1.8, 4.5),
    "cg_height":           (float, 0.25, 1.20),
    "weight_dist_front":   (float, 0.30, 0.80),
    "wheel_radius":        (float, 0.20, 0.60),
    "brake_bias_front":    (float, 0.30, 0.95),
    "max_brake_force":     (float, 2000, 60000),
    "final_drive":         (float, 2.0, 6.0),
    "driveline_efficiency": (float, 0.60, 1.00),
    "inertia_factor":      (float, 1.00, 1.30),
    "shift_rpm":           (float, 2000, 9000),
    "mu_slide_ratio":      (float, 0.40, 1.00),
    # road
    "mu":                  (float, 0.02, 1.40),
    "grade_pct":           (float, -30.0, 30.0),
    "headwind_kph":        (float, -80.0, 80.0),
    "air_density":         (float, 0.60, 1.40),
    # manoeuvre
    "v0_kph":              (float, 5.0, 350.0),
    "reaction_time":       (float, 0.0, 5.0),
    "pedal":               (float, 0.05, 1.00),
}


def clean(payload: dict) -> dict:
    """Coerce and clamp incoming form values; ignore anything unrecognised."""
    out = {}
    for key, (cast, lo, hi) in FIELD_SPEC.items():
        if key not in payload or payload[key] in ("", None):
            continue
        try:
            val = cast(payload[key])
        except (TypeError, ValueError):
            continue
        if not np.isfinite(val):
            continue
        out[key] = min(max(val, lo), hi)

    out["abs_enabled"] = str(payload.get("abs_enabled", "on")).lower() in (
        "on", "true", "1", "yes")

    dt = str(payload.get("drivetrain", "fwd")).lower()
    out["drivetrain"] = dt if dt in ("fwd", "rwd", "awd") else "fwd"
    out["surface"] = str(payload.get("surface", "Custom"))

    gears = payload.get("gear_ratios")
    if isinstance(gears, str) and gears.strip():
        try:
            parsed = [float(g) for g in gears.replace(",", " ").split()]
            if 1 <= len(parsed) <= 10 and all(0.3 < g < 8 for g in parsed):
                out["gear_ratios"] = tuple(parsed)
        except ValueError:
            pass
    return out


def build(cfg: dict) -> tuple[Vehicle, Road, dict]:
    """Split the cleaned config into Vehicle, Road and manoeuvre settings."""
    veh_fields = {k: v for k, v in cfg.items()
                  if k in Vehicle.__dataclass_fields__}
    road_fields = {k: v for k, v in cfg.items()
                   if k in Road.__dataclass_fields__ and k != "name"}
    veh = Vehicle(**veh_fields)
    road = Road(name=cfg.get("surface", "Custom"), **road_fields)
    move = {
        "v0_kph": cfg.get("v0_kph", 100.0),
        "reaction_time": cfg.get("reaction_time", 0.0),
        "pedal": cfg.get("pedal", 1.0),
    }
    return veh, road, move


def thin(arr: np.ndarray, n: int = 240) -> list[float]:
    """Downsample a 1 kHz history to n points so the JSON stays small."""
    arr = np.asarray(arr, dtype=float)
    if arr.size <= n:
        return [round(float(x), 4) for x in arr]
    idx = np.linspace(0, arr.size - 1, n).astype(int)
    return [round(float(x), 4) for x in arr[idx]]


@app.get("/")
def index():
    return render_template("index.html",
                           surfaces=SURFACES,
                           defaults=Vehicle().to_dict(),
                           glossary=GLOSSARY, g=entry,
                           metric_help={k: {"term": v["term"],
                                            "short": v["short"],
                                            "typical": v["typical"]}
                                        for k, v in GLOSSARY.items()})


@app.post("/api/simulate")
def api_simulate():
    cfg = clean(request.get_json(force=True, silent=True) or {})
    veh, road, move = build(cfg)
    v0 = move["v0_kph"]

    stop = simulate_braking(veh, road, v0,
                            reaction_time=move["reaction_time"],
                            pedal=move["pedal"])
    acc = simulate_acceleration(veh, road, 180)

    def nan_safe(x):
        return None if not np.isfinite(x) else round(float(x), 2)

    return jsonify({
        "metrics": {
            "stopping_distance": round(stop["stopping_distance"], 2),
            "braking_distance": round(stop["braking_distance"], 2),
            "reaction_distance": round(stop["reaction_distance"], 2),
            "ideal_distance": round(stop["ideal_distance"], 2),
            "textbook_distance": round(stop["textbook_distance"], 2),
            "abs_enabled": veh.abs_enabled,
            "stopping_time": round(stop["stopping_time"], 2),
            "peak_decel_g": round(stop["peak_decel_g"], 3),
            "mean_decel_g": round(stop["mean_decel_g"], 3),
            "efficiency_pct": round(
                100 * stop["ideal_distance"] / max(stop["braking_distance"], 1e-6), 1),
            "any_lock": stop["any_lock"],
            "stopped": stop["stopped"],
            "t_0_60kph": nan_safe(acc["t_0_60kph"]),
            "t_0_100kph": nan_safe(acc["t_0_100kph"]),
            "launch_g": round(acc["launch_g"], 3),
            "top_speed_kph": round(top_speed(veh, road), 1),
        },
        "trace": {
            "t": thin(stop["t"]),
            "v_kph": thin(stop["v_kph"]),
            "x": thin(stop["x"]),
            "g": thin(stop["g"]),
            "n_front": thin(stop["n_front"] / 1000),
            "n_rear": thin(stop["n_rear"] / 1000),
            "t_loads": thin(stop["t"][1:]),
        },
        "accel": {
            "t": thin(acc["t"], 200),
            "v_kph": thin(acc["v_kph"], 200),
            "gear": thin(acc["gear"], 200),
        },
        "table": summary_table(veh, road, pedal=move["pedal"]),
        "echo": {"surface": road.name, "mu": road.mu, "drivetrain": veh.drivetrain},
    })


@app.post("/api/sweeps")
def api_sweeps():
    """
    The parameter studies. Split from /api/simulate because each curve is a
    full re-integration, so the page can show the stop trace immediately and
    fill these in when they arrive.
    """
    cfg = clean(request.get_json(force=True, silent=True) or {})
    veh, road, move = build(cfg)
    v0 = move["v0_kph"]

    speeds = np.linspace(20, 160, 15)
    surface_curves = [
        {"label": f"{name} (mu {m})",
         "x": speeds.round(1).tolist(),
         "y": [round(float(d), 2) for d in
               sweep(veh, Road(name, m, grade_pct=road.grade_pct),
                     "v0_kph", speeds, pedal=move["pedal"])]}
        for name, m in SURFACES.items()
    ]

    mus = np.linspace(0.08, 1.05, 20)
    masses = np.linspace(800, 3000, 18)
    grades = np.linspace(-15, 15, 19)
    biases, bias_dists = bias_study(veh, road, v0, n=25,
                                   pedal=move["pedal"])
    optimum = best_bias(biases, bias_dists, veh.brake_bias_front)
    here = simulate_braking(veh, road, v0, pedal=move["pedal"])["braking_distance"]

    return jsonify({
        "surfaces": surface_curves,
        "mu": {"x": mus.round(3).tolist(),
               "y": [round(float(d), 2) for d in sweep(veh, road, "mu", mus, v0, pedal=move["pedal"])],
               "marker": road.mu},
        "mass": {"x": masses.round(0).tolist(),
                 "y": [round(float(d), 2) for d in
                       sweep(veh, road, "mass", masses, v0, pedal=move["pedal"])],
                 "marker": veh.mass},
        "grade": {"x": grades.round(1).tolist(),
                  "y": [round(float(d), 2) for d in
                        sweep(veh, road, "grade_pct", grades, v0, pedal=move["pedal"])],
                  "marker": road.grade_pct},
        "bias": {"x": (biases * 100).round(1).tolist(),
                 "y": [round(float(d), 2) for d in bias_dists],
                 "marker": round(veh.brake_bias_front * 100, 1),
                 "best": round(optimum * 100, 1)},
        "best_bias_pct": round(optimum * 100, 1),
        "bias_gain_m": round(max(here - float(np.min(bias_dists)), 0.0), 2),
        "analytic_bias_pct": round(100 * ideal_brake_bias(veh, road), 1),
    })


@app.post("/api/compare")
def api_compare():
    """Same manoeuvre run across every stored surface — the comparison table."""
    cfg = clean(request.get_json(force=True, silent=True) or {})
    veh, road, move = build(cfg)
    rows = []
    for name, m in SURFACES.items():
        r = simulate_braking(veh, Road(name, m,
                                       grade_pct=road.grade_pct,
                                       headwind_kph=road.headwind_kph),
                             move["v0_kph"],
                             reaction_time=move["reaction_time"],
                             pedal=move["pedal"])
        rows.append({
            "surface": name, "Mu": m,
            "stopping_distance": round(r["stopping_distance"], 1),
            "stopping_time": round(r["stopping_time"], 2),
            "peak_decel_g": round(r["peak_decel_g"], 2),
        })
    return jsonify({"rows": rows})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
