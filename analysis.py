"""
analysis.py
Parameter studies for the vehicle dynamics simulator.

Run:  python analysis.py
Writes six PNG figures into ./figures and prints a summary table.
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Console encoding varies by platform (Windows defaults to cp1252, which
# can't encode mu); the summary table below prints it, so force UTF-8.
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from glossary import make_glossary_md
from vehicle_dynamics import (
    Vehicle, Road, SURFACES, G,
    simulate_braking, simulate_acceleration, sweep, bias_study,
    summary_table, top_speed,
)

OUT = Path("figures")
OUT.mkdir(exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 120,
    "font.size": 9,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def save(fig, name: str) -> None:
    path = OUT / name
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {path}")


# 1 -------------------------------------------------------------------------
def fig_braking_traces(v0=100.0):
    """Speed, distance and deceleration histories across surfaces."""
    fig, ax = plt.subplots(1, 3, figsize=(11, 3.4))
    for name, mu in SURFACES.items():
        r = simulate_braking(Vehicle(), Road(name, mu), v0)
        ax[0].plot(r["t"], r["v_kph"], label=f"{name} (μ={mu})")
        ax[1].plot(r["t"], r["x"])
        ax[2].plot(r["t"][1:], r["g"][1:])
    ax[0].set(xlabel="Time (s)", ylabel="Speed (km/h)",
              title=f"Braking from {v0:.0f} km/h")
    ax[1].set(xlabel="Time (s)", ylabel="Distance (m)", title="Distance travelled")
    ax[2].set(xlabel="Time (s)", ylabel="Deceleration (g)", title="Deceleration")
    ax[0].legend(fontsize=7, frameon=False)
    save(fig, "01_braking_traces.png")


# 2 -------------------------------------------------------------------------
def fig_distance_vs_speed():
    """Stopping distance vs initial speed — the v^2 relationship."""
    speeds = np.linspace(20, 160, 25)
    fig, ax = plt.subplots(figsize=(6, 4))
    for name, mu in SURFACES.items():
        d = sweep(Vehicle(), Road(name, mu), "v0_kph", speeds)
        ax.plot(speeds, d, marker="o", ms=3, label=f"{name} (μ={mu})")
    ax.set(xlabel="Initial speed (km/h)", ylabel="Braking distance (m)",
           title="Braking distance scales with the square of speed")
    ax.legend(fontsize=7, frameon=False)
    save(fig, "02_distance_vs_speed.png")


# 3 -------------------------------------------------------------------------
def fig_friction_and_mass():
    """Sensitivity to tyre-road friction and to vehicle mass."""
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))

    mus = np.linspace(0.1, 1.0, 30)
    for v0 in (60, 100, 140):
        d = sweep(Vehicle(), Road(), "mu", mus, v0_kph=v0)
        ax[0].plot(mus, d, label=f"{v0} km/h")
    ax[0].set(xlabel="Friction coefficient μ", ylabel="Braking distance (m)",
              title="Distance vs tyre-road friction")
    ax[0].legend(frameon=False)

    masses = np.linspace(1100, 2400, 30)
    for name, mu in [("Dry asphalt", 0.90), ("Wet asphalt", 0.55),
                     ("Packed snow", 0.25)]:
        d = sweep(Vehicle(), Road(name, mu), "mass", masses, v0_kph=100)
        ax[1].plot(masses, d, label=name)
    ax[1].set(xlabel="Vehicle mass (kg)", ylabel="Braking distance (m)",
              title="Distance vs load (100 km/h)")
    ax[1].legend(frameon=False)
    save(fig, "03_friction_and_mass.png")


# 4 -------------------------------------------------------------------------
def fig_load_transfer(v0=100.0):
    """Axle normal loads and their friction limits during a stop."""
    veh, road = Vehicle(), Road()
    r = simulate_braking(veh, road, v0)
    t = r["t"][1:]
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))

    ax[0].plot(t, r["n_front"] / 1000, label="Front axle")
    ax[0].plot(t, r["n_rear"] / 1000, label="Rear axle")
    ax[0].axhline(veh.mass * G * veh.weight_dist_front / 1000, ls="--", lw=0.8,
                  color="grey", label="Static front")
    ax[0].set(xlabel="Time (s)", ylabel="Normal load (kN)",
              title="Longitudinal load transfer")
    ax[0].legend(frameon=False, fontsize=8)

    biases, dists = bias_study(veh, road, v0)
    best = biases[int(np.argmin(dists))]
    ax[1].plot(biases * 100, dists)
    ax[1].axvline(best * 100, ls="--", color="crimson", lw=0.9,
                  label=f"Optimum {best*100:.0f}% front")
    ax[1].axvline(veh.brake_bias_front * 100, ls=":", color="grey", lw=0.9,
                  label="As modelled")
    ax[1].set(xlabel="Front brake bias (%)", ylabel="Braking distance (m)",
              title="Brake balance optimisation")
    ax[1].legend(frameon=False, fontsize=8)
    save(fig, "04_load_transfer_and_bias.png")


# 5 -------------------------------------------------------------------------
def fig_gradient():
    """Effect of road gradient on braking distance."""
    grades = np.linspace(-12, 12, 25)
    fig, ax = plt.subplots(figsize=(6, 4))
    for name, mu in [("Dry asphalt", 0.90), ("Wet asphalt", 0.55),
                     ("Packed snow", 0.25)]:
        d = sweep(Vehicle(), Road(name, mu), "grade_pct", grades, v0_kph=80)
        ax.plot(grades, d, marker="o", ms=3, label=name)
    ax.axvline(0, lw=0.8, color="grey")
    ax.set(xlabel="Road gradient (%)   ← downhill | uphill →",
           ylabel="Braking distance (m)",
           title="Gradient effect on an 80 km/h stop")
    ax.legend(frameon=False)
    save(fig, "05_gradient.png")


# 6 -------------------------------------------------------------------------
def fig_powertrain():
    """Speed-torque behaviour: engine curve, tractive effort, acceleration."""
    veh, road = Vehicle(), Road()
    acc = simulate_acceleration(veh, road, 180)
    rpm, kw = veh.power_curve()

    fig, ax = plt.subplots(1, 3, figsize=(11, 3.4))

    ax[0].plot(rpm, veh.engine_torque(rpm), color="tab:blue")
    ax0b = ax[0].twinx()
    ax0b.plot(rpm, kw, color="tab:red", ls="--")
    ax0b.set_ylabel("Power (kW)", color="tab:red")
    ax0b.grid(False)
    ax[0].set(xlabel="Engine speed (rpm)", ylabel="Torque (Nm)",
              title="Engine speed-torque curve")

    for i, gr in enumerate(veh.gear_ratios):
        ratio = gr * veh.final_drive
        v = np.linspace(1, veh.shift_rpm * 2 * np.pi / 60 *
                        veh.wheel_radius / ratio, 200)
        rp = v / veh.wheel_radius * ratio * 60 / (2 * np.pi)
        f = (veh.engine_torque(rp) * ratio * veh.driveline_efficiency
             / veh.wheel_radius)
        ax[1].plot(v * 3.6, f / 1000, lw=1, label=f"Gear {i+1}")
    vv = np.linspace(0, 250 / 3.6, 200)
    res = (0.5 * road.air_density * veh.cd * veh.frontal_area * vv**2
           + veh.crr * veh.mass * G)
    ax[1].plot(vv * 3.6, res / 1000, "k--", lw=1.2, label="Road load")
    ax[1].set(xlabel="Speed (km/h)", ylabel="Tractive force (kN)",
              title="Tractive effort vs road load", xlim=(0, 250))
    ax[1].legend(fontsize=7, frameon=False, ncol=2)

    ax[2].plot(acc["t"], acc["v_kph"], color="tab:green")
    ax2b = ax[2].twinx()
    ax2b.step(acc["t"], acc["gear"], color="grey", lw=0.8, alpha=0.7)
    ax2b.set_ylabel("Gear", color="grey")
    ax2b.grid(False)
    ax[2].set(xlabel="Time (s)", ylabel="Speed (km/h)",
              title=f"0-100 km/h in {acc['t_0_100kph']:.2f} s")
    save(fig, "06_powertrain.png")


# 7 -------------------------------------------------------------------------
def fig_abs():
    """What lock-up costs: same stop with and without ABS."""
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))

    surfaces = list(SURFACES.items())
    x = np.arange(len(surfaces))
    with_abs, without = [], []
    for name, mu in surfaces:
        with_abs.append(simulate_braking(Vehicle(abs_enabled=True),
                                         Road(name, mu), 100)["braking_distance"])
        without.append(simulate_braking(Vehicle(abs_enabled=False),
                                        Road(name, mu), 100)["braking_distance"])
    ax[0].bar(x - 0.2, with_abs, 0.4, label="ABS")
    ax[0].bar(x + 0.2, without, 0.4, label="Locked wheels")
    ax[0].set_xticks(x)
    ax[0].set_xticklabels([n for n, _ in surfaces], rotation=35, ha="right",
                          fontsize=7)
    ax[0].set(ylabel="Braking distance (m)", title="Lock-up penalty at 100 km/h")
    ax[0].legend(frameon=False)

    for enabled, label in [(True, "ABS"), (False, "Locked wheels")]:
        veh = Vehicle(abs_enabled=enabled)
        b, d = bias_study(veh, Road(), 100)
        ax[1].plot(b * 100, d, label=label)
    ax[1].set(xlabel="Front brake bias (%)", ylabel="Braking distance (m)",
              title="Bias only matters once wheels lock")
    ax[1].legend(frameon=False)
    save(fig, "07_abs.png")


def main():
    make_glossary_md()
    print("Wrote GLOSSARY.md")
    print("Generating figures...")
    fig_braking_traces()
    fig_distance_vs_speed()
    fig_friction_and_mass()
    fig_load_transfer()
    fig_gradient()
    fig_powertrain()
    fig_abs()

    veh, road = Vehicle(), Road()
    print(f"\n{veh.name} — {road.name} (μ={road.mu})")
    header = list(summary_table(veh, road)[0].keys())
    print(" | ".join(f"{h:>21}" for h in header))
    for row in summary_table(veh, road):
        print(" | ".join(f"{str(v):>21}" for v in row.values()))

    acc = simulate_acceleration(veh, road)
    print(f"\n0-60 km/h  : {acc['t_0_60kph']:.2f} s")
    print(f"0-100 km/h : {acc['t_0_100kph']:.2f} s")
    print(f"Top speed  : {top_speed(veh, road):.0f} km/h")


if __name__ == "__main__":
    main()
