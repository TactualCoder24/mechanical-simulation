"""
vehicle_dynamics.py
Longitudinal vehicle dynamics: braking, traction and acceleration.

Physics implemented
-------------------
  m_eff * dv/dt = -F_brake - F_aero - F_roll - F_grade        (braking)
  m_eff * dv/dt =  F_drive - F_aero - F_roll - F_grade        (acceleration)

  F_aero  = 0.5 * rho * Cd * A * v^2
  F_roll  = Crr * m * g * cos(theta)
  F_grade = m * g * sin(theta)
  F_brake = min(demanded axle force, mu * N_axle)   per axle, so a locked
            axle only ever delivers its friction limit

Longitudinal load transfer is included:
  N_front = m*g*cos(th)*wdf + m*a*h/L
  N_rear  = m*g*cos(th)*(1-wdf) - m*a*h/L
(a > 0 for deceleration; the sign flips for acceleration.)

Everything is SI internally. Author-facing helpers convert km/h <-> m/s.
"""

from __future__ import annotations

from dataclasses import KW_ONLY, dataclass, asdict, replace
from typing import Sequence

import numpy as np

G = 9.81            # m/s^2
RHO_AIR = 1.225     # kg/m^3 at sea level, 15 C


# --------------------------------------------------------------------------
# Parameter containers
# --------------------------------------------------------------------------
@dataclass
class Vehicle:
    """Vehicle parameter set. Defaults ~ a mid-size C-segment hatchback."""

    name: str = "Baseline hatchback"

    # mass and geometry
    mass: float = 1500.0            # kerb + payload [kg]
    wheelbase: float = 2.70         # L [m]
    cg_height: float = 0.55         # h [m]
    weight_dist_front: float = 0.60 # static fraction of weight on front axle

    # aerodynamics and rolling
    cd: float = 0.32                # drag coefficient [-]
    frontal_area: float = 2.20      # A [m^2]
    crr: float = 0.012              # rolling resistance coefficient [-]

    # wheels and brakes
    wheel_radius: float = 0.32      # rolling radius [m]
    brake_bias_front: float = 0.65  # fraction of brake torque to front axle
    max_brake_force: float = 18000.0  # brake system capability at tyre [N]
    abs_enabled: bool = True        # ABS holds each axle at peak mu

    # driveline
    drivetrain: str = "fwd"         # "fwd" | "rwd" | "awd"
    final_drive: float = 3.90
    gear_ratios: Sequence[float] = (3.55, 2.05, 1.38, 1.03, 0.81)
    driveline_efficiency: float = 0.90
    shift_rpm: float = 6200.0
    idle_rpm: float = 900.0
    inertia_factor: float = 1.05    # rotating mass -> effective mass multiplier

    # engine torque curve: rpm -> torque [Nm], linearly interpolated
    torque_rpm: Sequence[float] = (900, 1500, 2000, 3000, 4000, 5000, 6000, 6500)
    torque_nm: Sequence[float] = (110, 165, 200, 240, 245, 230, 200, 170)

    # ------------------------------------------------------------------
    def engine_torque(self, rpm: float | np.ndarray) -> np.ndarray:
        """Interpolated engine torque [Nm]. Clamped outside the curve."""
        return np.interp(rpm, self.torque_rpm, self.torque_nm,
                         left=self.torque_nm[0], right=0.0)

    def driven_load_fraction(self, n_front: float, n_rear: float) -> float:
        """Normal load available to the driven axle [N]."""
        if self.drivetrain == "fwd":
            return n_front
        if self.drivetrain == "rwd":
            return n_rear
        return n_front + n_rear

    def power_curve(self) -> tuple[np.ndarray, np.ndarray]:
        """(rpm, power in kW) sampled across the torque curve."""
        rpm = np.linspace(min(self.torque_rpm), max(self.torque_rpm), 200)
        trq = self.engine_torque(rpm)
        kw = trq * rpm * 2 * np.pi / 60 / 1000
        return rpm, kw

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Road:
    """
    Road / environment conditions.

    Everything after `mu` is keyword-only: these get passed around a lot and a
    positional call silently shifts every field if one is ever inserted.
    """

    name: str = "Dry asphalt"
    mu: float = 0.90          # peak tyre-road friction coefficient
    _: KW_ONLY = None
    mu_slide_ratio: float = 0.75  # sliding mu / peak mu once a wheel locks
    grade_pct: float = 0.0    # +ve uphill, -ve downhill [%]
    air_density: float = RHO_AIR
    headwind_kph: float = 0.0

    @property
    def theta(self) -> float:
        """Road angle [rad] from grade percentage."""
        return float(np.arctan(self.grade_pct / 100.0))


# Handy presets for the sweeps and the web UI.
SURFACES = {
    "Dry asphalt": 0.90,
    "Worn asphalt": 0.75,
    "Wet asphalt": 0.55,
    "Gravel": 0.42,
    "Packed snow": 0.25,
    "Ice": 0.12,
}


# --------------------------------------------------------------------------
# Force model
# --------------------------------------------------------------------------
def resistive_forces(v: float, veh: Vehicle, road: Road) -> tuple[float, float, float]:
    """Aerodynamic drag, rolling resistance and grade force [N] at speed v."""
    v_air = v + road.headwind_kph / 3.6
    f_aero = 0.5 * road.air_density * veh.cd * veh.frontal_area * v_air * abs(v_air)
    f_roll = veh.crr * veh.mass * G * np.cos(road.theta) * np.sign(max(v, 1e-6))
    f_grade = veh.mass * G * np.sin(road.theta)
    return f_aero, f_roll, f_grade


def axle_loads(veh: Vehicle, road: Road, a_long: float) -> tuple[float, float]:
    """
    Static load + longitudinal transfer.
    a_long > 0 means deceleration (load moves forward).
    """
    static = veh.mass * G * np.cos(road.theta)
    transfer = veh.mass * a_long * veh.cg_height / veh.wheelbase
    n_f = static * veh.weight_dist_front + transfer
    n_r = static * (1 - veh.weight_dist_front) - transfer
    return max(n_f, 0.0), max(n_r, 0.0)


def brake_force(veh: Vehicle, road: Road, a_prev: float,
                pedal: float = 1.0,
                ideal_bias: bool = False) -> tuple[float, bool, bool]:
    """
    Total braking force at the tyres [N] with per-axle friction clamping.
    Returns (force, front_locked, rear_locked).

    ideal_bias=True models a perfectly balanced system (or ideal ABS): the
    demand is distributed so both axles reach mu*N together, giving the
    shortest stop physically available under these conditions. That run is
    the reference the brake efficiency figure is measured against.
    """
    n_f, n_r = axle_loads(veh, road, a_prev)
    demand = pedal * veh.max_brake_force
    if ideal_bias:
        return min(demand, road.mu * (n_f + n_r)), False, False

    d_f = demand * veh.brake_bias_front
    d_r = demand * (1 - veh.brake_bias_front)
    cap_f, cap_r = road.mu * n_f, road.mu * n_r
    lock_f, lock_r = d_f > cap_f, d_r > cap_r

    # An axle asked for more than it can hold either rides its peak (ABS
    # modulating just below lock-up) or slides at the lower kinetic value.
    slide = road.mu * road.mu_slide_ratio
    f_f = cap_f if not lock_f else (cap_f if veh.abs_enabled else slide * n_f)
    f_r = cap_r if not lock_r else (cap_r if veh.abs_enabled else slide * n_r)
    f_f = min(d_f, f_f) if not lock_f else f_f
    f_r = min(d_r, f_r) if not lock_r else f_r
    return f_f + f_r, lock_f, lock_r


def drive_force(veh: Vehicle, road: Road, v: float,
                a_prev: float) -> tuple[float, int, float]:
    """
    Tractive force [N] at speed v, picking the best gear.
    Returns (force, gear_index, engine_rpm).
    """
    n_f, n_r = axle_loads(veh, road, -abs(a_prev))   # accel -> load to rear
    traction_limit = road.mu * veh.driven_load_fraction(n_f, n_r)

    best_f, best_gear, best_rpm = 0.0, 0, veh.idle_rpm
    for i, gr in enumerate(veh.gear_ratios):
        ratio = gr * veh.final_drive
        rpm = max(v / veh.wheel_radius * ratio * 60 / (2 * np.pi), veh.idle_rpm)
        if rpm > veh.shift_rpm and i < len(veh.gear_ratios) - 1:
            continue
        f = (veh.engine_torque(rpm) * ratio *
             veh.driveline_efficiency / veh.wheel_radius)
        if f > best_f:
            best_f, best_gear, best_rpm = float(f), i, float(rpm)

    return min(best_f, traction_limit), best_gear, best_rpm


# --------------------------------------------------------------------------
# Simulations
# --------------------------------------------------------------------------
def auto_dt(veh: Vehicle, road: Road, v0_kph: float,
            target_steps: int = 6000, max_dt: float = 0.005) -> float:
    """
    Step size that gives ~target_steps over the expected stop, clamped to
    [0.1 ms, 5 ms]. A low-grip stop lasts far longer than a dry one, so a
    fixed 1 kHz step would make those runs needlessly expensive without
    improving accuracy — deceleration is close to constant either way.
    """
    v0 = v0_kph / 3.6
    decel = max(road.mu * G * np.cos(road.theta) + G * np.sin(road.theta), 0.15)
    t_est = min(v0 / decel, 60.0)
    return float(np.clip(t_est / target_steps, 1e-4, max_dt))


def simulate_braking(veh: Vehicle, road: Road, v0_kph: float,
                     dt: float | str = "auto", reaction_time: float = 0.0,
                     pedal: float = 1.0, t_max: float = 60.0,
                     ideal_bias: bool = False, reference: bool = True) -> dict:
    """
    Full-stop braking event from v0_kph, explicit Euler.

    dt="auto" scales the step to the expected stop duration (see auto_dt);
    pass a float to pin it, e.g. dt=0.001 for a fixed 1 kHz run.
    Returns time histories plus summary metrics.
    """
    if dt == "auto":
        dt = auto_dt(veh, road, v0_kph)
    v = v0_kph / 3.6
    m_eff = veh.mass * veh.inertia_factor

    t_hist, v_hist, x_hist, a_hist = [0.0], [v], [0.0], [0.0]
    nf_hist, nr_hist, lock_hist = [], [], []
    x, t, a = 0.0, 0.0, 0.0
    reaction_distance = v * reaction_time

    while v > 0.01 and t < t_max:
        f_aero, f_roll, f_grade = resistive_forces(v, veh, road)
        f_b, lock_f, lock_r = brake_force(veh, road, a, pedal, ideal_bias)
        a = (f_b + f_aero + f_roll + f_grade) / m_eff   # +ve = deceleration

        v = max(v - a * dt, 0.0)
        x += v * dt
        t += dt

        n_f, n_r = axle_loads(veh, road, a)
        t_hist.append(t); v_hist.append(v); x_hist.append(x); a_hist.append(a)
        nf_hist.append(n_f); nr_hist.append(n_r)
        lock_hist.append(lock_f or lock_r)

    v0 = v0_kph / 3.6
    textbook = v0 ** 2 / (2 * road.mu * G) if road.mu > 0 else float("inf")

    # Reference stop: same vehicle, same road, perfect brake balance. Unlike
    # the textbook v^2/2*mu*g this accounts for drag, rolling resistance and
    # grade, so the efficiency ratio can never exceed 100%.
    if ideal_bias or not reference:
        ideal = x        # sweeps only need the distance, so skip the extra run
    else:
        ideal = simulate_braking(veh, road, v0_kph, dt=dt, pedal=pedal,
                                 t_max=t_max, ideal_bias=True,
                                 reference=False)["braking_distance"]

    return {
        "t": np.array(t_hist),
        "v": np.array(v_hist),
        "v_kph": np.array(v_hist) * 3.6,
        "x": np.array(x_hist),
        "a": np.array(a_hist),
        "g": np.array(a_hist) / G,
        "n_front": np.array(nf_hist),
        "n_rear": np.array(nr_hist),
        "stopping_distance": x + reaction_distance,
        "braking_distance": x,
        "reaction_distance": reaction_distance,
        "stopping_time": t + reaction_time,
        "peak_decel_g": float(np.max(a_hist) / G),
        "mean_decel_g": float(np.mean(a_hist[1:]) / G) if len(a_hist) > 1 else 0.0,
        "ideal_distance": ideal,
        "textbook_distance": textbook,
        "any_lock": bool(np.any(lock_hist)),
        "stopped": bool(v <= 0.01),
        "v0_kph": v0_kph,
    }


def simulate_acceleration(veh: Vehicle, road: Road, v_target_kph: float = 100.0,
                          dt: float = 0.004, t_max: float = 60.0) -> dict:
    """Standing-start acceleration run to v_target_kph."""
    v, x, t, a = 0.0, 0.0, 0.0, 0.0
    m_eff = veh.mass * veh.inertia_factor
    v_target = v_target_kph / 3.6

    t_hist, v_hist, x_hist, a_hist, gear_hist, rpm_hist, ft_hist = \
        [0.0], [0.0], [0.0], [0.0], [0], [veh.idle_rpm], [0.0]

    while v < v_target and t < t_max:
        f_aero, f_roll, f_grade = resistive_forces(v, veh, road)
        f_d, gear, rpm = drive_force(veh, road, v, a)
        a = (f_d - f_aero - f_roll - f_grade) / m_eff
        if a <= 0 and v < 0.1:
            break                       # cannot pull away
        v = max(v + a * dt, 0.0)
        x += v * dt
        t += dt
        t_hist.append(t); v_hist.append(v); x_hist.append(x)
        a_hist.append(a); gear_hist.append(gear); rpm_hist.append(rpm)
        ft_hist.append(f_d)

    v_arr = np.array(v_hist) * 3.6
    t_arr = np.array(t_hist)

    def time_to(kph: float) -> float:
        idx = np.argmax(v_arr >= kph)
        return float(t_arr[idx]) if v_arr.max() >= kph else float("nan")

    return {
        "t": t_arr,
        "v_kph": v_arr,
        "x": np.array(x_hist),
        "a": np.array(a_hist),
        "g": np.array(a_hist) / G,
        "gear": np.array(gear_hist) + 1,
        "rpm": np.array(rpm_hist),
        "tractive_force": np.array(ft_hist),
        "t_0_60kph": time_to(60),
        "t_0_100kph": time_to(100),
        "distance_at_target": float(x),
        "launch_g": float(np.max(a_hist) / G) if a_hist else 0.0,
    }


def top_speed(veh: Vehicle, road: Road, v_max_kph: float = 320.0) -> float:
    """Speed [km/h] where tractive force equals total resistance."""
    speeds = np.linspace(1, v_max_kph / 3.6, 800)
    for v in speeds:
        f_aero, f_roll, f_grade = resistive_forces(v, veh, road)
        f_d, _, _ = drive_force(veh, road, v, 0.0)
        if f_d <= f_aero + f_roll + f_grade:
            return float(v * 3.6)
    return v_max_kph


# --------------------------------------------------------------------------
# Parameter studies
# --------------------------------------------------------------------------
def sweep(veh: Vehicle, road: Road, parameter: str, values: Sequence[float],
          v0_kph: float = 100.0, metric: str = "braking_distance",
          pedal: float = 1.0,
          target_steps: int = 1200, max_dt: float = 0.02) -> np.ndarray:
    """
    Vary one parameter and record a braking metric.
    `parameter` is a Vehicle field, a Road field, or "v0_kph".

    Sweeps run at a coarser step than a single stop: the curve shape is what
    matters and 1200 steps holds the distance error under ~0.1 m.
    """
    out = []
    for val in values:
        # dataclasses.replace copies by field name — a positional rebuild
        # silently shifts every field if one is ever inserted.
        v, r = replace(veh), replace(road)
        speed = v0_kph
        if parameter == "v0_kph":
            speed = val
        elif hasattr(v, parameter):
            setattr(v, parameter, val)
        elif hasattr(r, parameter):
            setattr(r, parameter, val)
        else:
            raise KeyError(f"unknown parameter: {parameter}")
        out.append(simulate_braking(
            v, r, speed, pedal=pedal, reference=False,
            dt=auto_dt(v, r, speed, target_steps, max_dt))[metric])
    return np.array(out)


def ideal_brake_bias(veh: Vehicle, road: Road) -> float:
    """
    Brake bias that locks both axles simultaneously at the friction limit,
    i.e. the bias giving the shortest possible stop for this mu.
    """
    mu, h, L = road.mu, veh.cg_height, veh.wheelbase
    wdf = veh.weight_dist_front
    n_f = wdf + mu * h / L
    return float(n_f)   # fraction of mu*m*g that the front axle can take


def bias_study(veh: Vehicle, road: Road, v0_kph: float = 100.0,
               n: int = 29, pedal: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Braking distance as a function of front brake bias."""
    biases = np.linspace(0.30, 0.95, n)
    dists = sweep(veh, road, "brake_bias_front", biases, v0_kph, pedal=pedal)
    return biases, dists


def best_bias(biases: np.ndarray, dists: np.ndarray,
              current: float, tol: float = 0.02) -> float:
    """
    Pick the optimum from a bias sweep, breaking ties toward the current
    setting. On low grip the brakes out-muscle the tyres at every bias, so
    the curve goes flat and a plain argmin would report a meaningless
    "optimum" at whichever end of the sweep happens to come first.
    """
    flat = np.flatnonzero(dists <= dists.min() + tol)
    return float(biases[flat[np.argmin(np.abs(biases[flat] - current))]])


def summary_table(veh: Vehicle, road: Road,
                  speeds_kph: Sequence[float] = (40, 60, 80, 100, 120),
                  pedal: float = 1.0) -> list[dict]:
    """One row per test speed — the table used by the CLI and the web app."""
    rows = []
    for s in speeds_kph:
        r = simulate_braking(veh, road, s, pedal=pedal)
        rows.append({
            "Speed (km/h)": s,
            "Braking distance (m)": round(r["braking_distance"], 2),
            "Stopping time (s)": round(r["stopping_time"], 2),
            "Peak decel (g)": round(r["peak_decel_g"], 3),
            "Best possible (m)": round(r["ideal_distance"], 2),
            "Efficiency (%)": round(100 * r["ideal_distance"] /
                                    r["braking_distance"], 1),
        })
    return rows


if __name__ == "__main__":
    veh, road = Vehicle(), Road()
    print(f"{veh.name} on {road.name} (mu = {road.mu})\n")
    for row in summary_table(veh, road):
        print("  ".join(f"{k}: {v}" for k, v in row.items()))

    acc = simulate_acceleration(veh, road)
    print(f"\n0-100 km/h: {acc['t_0_100kph']:.2f} s   "
          f"top speed: {top_speed(veh, road):.0f} km/h")
