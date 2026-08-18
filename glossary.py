"""
glossary.py
Plain-language definitions for every mechanical term the simulator exposes.

One source of truth, consumed by all three front ends:
  server.py / index.html  — the "?" buttons and the glossary section
  app.py                  — Streamlit's help= tooltips
  make_glossary_md()      — writes GLOSSARY.md for the repo

Each entry:
  term    the name as a reader would say it
  symbol  the usual engineering symbol or unit, or "" if there isn't one
  short   one line, enough to unblock someone mid-form
  detail  a paragraph: what it physically is, and why it moves the answer
  typical representative values, so a number can be sanity-checked
"""

from __future__ import annotations

GLOSSARY: dict[str, dict[str, str]] = {

    # ---------------------------------------------------------------- road
    "mu": {
        "term": "Friction coefficient",
        "symbol": "μ",
        "short": "How much grip the tyre-road pair can generate, as a fraction "
                 "of the load pressing them together.",
        "detail": "The most important number in the whole simulation. Friction "
                  "force is μ times the normal load, so a tyre carrying 5 kN on "
                  "a surface with μ = 0.9 can produce at most 4.5 kN of braking "
                  "force before it slides. Because it scales the load, μ sets "
                  "the maximum deceleration directly: a = μg. This is the peak "
                  "value, reached just before the wheel locks.",
        "typical": "0.9 dry asphalt · 0.55 wet · 0.25 packed snow · 0.12 ice",
    },
    "mu_slide_ratio": {
        "term": "Sliding-to-peak friction ratio",
        "symbol": "μ_slide / μ_peak",
        "short": "How much grip is left once a tyre stops rolling and starts "
                 "skidding.",
        "detail": "A tyre grips best at a small slip ratio — rolling, but "
                  "deforming and creeping slightly against the road. Once it "
                  "locks and slides, the rubber shears instead of gripping and "
                  "friction drops. That gap is the entire reason ABS exists. "
                  "Set this to 1.0 and lock-up costs nothing, which is not how "
                  "tyres behave.",
        "typical": "0.7-0.8 on dry asphalt; the gap narrows on ice",
    },
    "grade_pct": {
        "term": "Gradient",
        "symbol": "%",
        "short": "Road slope: rise over run as a percentage. Positive is "
                 "uphill.",
        "detail": "Gravity acts along the slope with force m·g·sin θ. Uphill "
                  "that force helps you stop; downhill it fights the brakes and "
                  "stretches the distance. A 10% grade is about 5.7 degrees and "
                  "contributes roughly 0.1 g — small next to a 0.9 g stop, but "
                  "large next to a 0.25 g stop on snow, which is why gradient "
                  "matters most exactly where grip is worst.",
        "typical": "Motorway limits are usually under 6%; steep hill roads reach 15%",
    },
    "headwind_kph": {
        "term": "Headwind",
        "symbol": "km/h",
        "short": "Air moving toward the vehicle. Adds to the speed the body "
                 "sees.",
        "detail": "Drag depends on airspeed, not ground speed, so a headwind "
                  "raises the aerodynamic force and shortens the stop slightly. "
                  "Since drag goes with the square of airspeed, the effect is "
                  "noticeable at motorway speed and negligible in town.",
        "typical": "A strong natural headwind is 20-40 km/h",
    },

    # ----------------------------------------------------------- manoeuvre
    "v0_kph": {
        "term": "Initial speed",
        "symbol": "v₀",
        "short": "How fast the vehicle is going when braking starts.",
        "detail": "Kinetic energy is ½mv², and the brakes have to dissipate all "
                  "of it, so stopping distance grows with the square of speed. "
                  "Doubling speed roughly quadruples the distance. This is the "
                  "single least intuitive result in vehicle dynamics and the "
                  "reason the distance-versus-speed curve bends upward.",
        "typical": "50 km/h urban · 100 km/h highway",
    },
    "reaction_time": {
        "term": "Driver reaction time",
        "symbol": "s",
        "short": "Delay between seeing a hazard and the brakes taking effect.",
        "detail": "During this window the vehicle travels at full speed with no "
                  "braking at all, so the distance added is simply v₀ × t. At "
                  "100 km/h, one second of reaction is 27.8 m — often more than "
                  "half the total stopping distance. Set it to zero to isolate "
                  "the vehicle's own performance; set it to a realistic value "
                  "to model a stop as a driver would experience it.",
        "typical": "0.7-1.5 s alert · 2 s or more when distracted",
    },
    "pedal": {
        "term": "Pedal effort",
        "symbol": "%",
        "short": "How hard the driver presses, as a fraction of the brake "
                 "system's capability.",
        "detail": "This sets the demanded braking force before the tyres get a "
                  "say. Below the friction limit the tyres deliver exactly what "
                  "is asked. Above it they saturate. Without ABS, backing off "
                  "to just under lock-up can give a shorter stop than mashing "
                  "the pedal, which is what threshold braking means and what "
                  "this slider lets you demonstrate.",
        "typical": "100% is a panic stop; threshold braking sits around 80-90%",
    },

    # ------------------------------------------------------------- vehicle
    "mass": {
        "term": "Mass",
        "symbol": "m",
        "short": "Total vehicle mass including occupants and cargo.",
        "detail": "Mass affects braking far less than most people expect. "
                  "Friction force scales with weight (μmg) and so does inertia "
                  "(m), so the m cancels and deceleration is roughly μg "
                  "regardless of load. What mass does change is the aerodynamic "
                  "and rolling contributions relative to inertia, tyre heating, "
                  "and brake energy — a heavier vehicle dumps more energy into "
                  "the discs for the same stop.",
        "typical": "1200 kg hatchback · 1600 kg saloon · 2500 kg SUV",
    },
    "cd": {
        "term": "Drag coefficient",
        "symbol": "Cd",
        "short": "How cleanly the body slips through air, independent of its "
                 "size.",
        "detail": "A dimensionless shape factor. It appears in the drag force "
                  "½ρCdAv², so it always acts through the product Cd·A — a "
                  "slippery shape with a huge frontal area can drag more than a "
                  "blunt small one. During braking, drag helps you stop; during "
                  "acceleration it is what eventually caps top speed.",
        "typical": "0.23 modern EV · 0.32 hatchback · 0.45 pickup",
    },
    "frontal_area": {
        "term": "Frontal area",
        "symbol": "A",
        "short": "Silhouette area of the vehicle seen head-on.",
        "detail": "The second half of the drag term. Roughly height times width "
                  "times about 0.85 to account for the rounded outline. Doubling "
                  "it doubles the drag force at any given speed.",
        "typical": "2.0-2.3 m² car · 2.8-3.5 m² SUV or van",
    },
    "crr": {
        "term": "Rolling resistance coefficient",
        "symbol": "Crr",
        "short": "Energy lost to the tyre flexing as it rolls, as a fraction "
                 "of the load carried.",
        "detail": "Rubber deforming at the contact patch does not give back all "
                  "the energy it absorbs, and that hysteresis shows up as a "
                  "retarding force Crr·m·g. Unlike drag it barely changes with "
                  "speed, so it dominates resistance at low speed and fades "
                  "into insignificance at high speed. Falls with higher tyre "
                  "pressure; rises sharply on soft ground.",
        "typical": "0.008 low-rolling-resistance tyre · 0.012 normal · 0.03 sand",
    },
    "wheelbase": {
        "term": "Wheelbase",
        "symbol": "L",
        "short": "Distance from front axle centre to rear axle centre.",
        "detail": "Sets the lever arm that resists pitching. Load transfer "
                  "under braking is m·a·h/L, so a longer wheelbase transfers "
                  "less weight forward for the same deceleration, keeping the "
                  "rear axle loaded and useful. Long-wheelbase vehicles are "
                  "correspondingly less prone to nose-dive and rear lock-up.",
        "typical": "2.5 m small hatchback · 2.9 m saloon · 3.5 m van",
    },
    "cg_height": {
        "term": "Centre of gravity height",
        "symbol": "h",
        "short": "How high above the road the vehicle's mass effectively acts.",
        "detail": "The other half of the load-transfer term m·a·h/L. Braking "
                  "force acts at road level while inertia acts at the CG, and "
                  "that vertical offset creates the pitching moment that pushes "
                  "the nose down. A tall vehicle transfers much more load, "
                  "unloading the rear axle to the point where the rear brakes "
                  "have little left to work with.",
        "typical": "0.45 m sports car · 0.55 m hatchback · 0.75 m SUV",
    },
    "weight_dist_front": {
        "term": "Static weight distribution",
        "symbol": "%",
        "short": "Share of the vehicle's weight resting on the front axle when "
                 "stationary.",
        "detail": "Fixes the starting point that load transfer works from. A "
                  "front-engined front-wheel-drive car carries most of its mass "
                  "forward, so its front tyres already have the grip to do most "
                  "of the braking, which is why its brake bias is set so far "
                  "forward. A mid-engined layout starts near 50/50 and can use "
                  "its rear brakes far more.",
        "typical": "60-65% front for FWD · near 50% for mid-engined",
    },
    "wheel_radius": {
        "term": "Rolling radius",
        "symbol": "r",
        "short": "Effective radius of the loaded tyre, from axle centre to road.",
        "detail": "Converts between torque and force, and between road speed "
                  "and engine rpm. Tractive force is wheel torque divided by "
                  "this radius, so a smaller wheel multiplies force but also "
                  "raises engine rpm for a given road speed. Slightly less than "
                  "the unloaded radius because the tyre squashes under load.",
        "typical": "0.30-0.35 m for most passenger cars",
    },

    # ------------------------------------------------------------- brakes
    "brake_bias_front": {
        "term": "Brake bias",
        "symbol": "%",
        "short": "Share of total braking effort sent to the front axle.",
        "detail": "The brakes split effort in a fixed ratio, but the load on "
                  "each axle changes as the vehicle pitches forward. Ideal bias "
                  "matches the split to the load so both axles reach their "
                  "friction limit at the same instant. Too far forward and the "
                  "fronts lock while the rear is still loafing; too far back "
                  "and the rear locks, which is far worse because a sliding "
                  "rear axle makes the vehicle unstable in yaw.",
        "typical": "60-70% front on a road car",
    },
    "max_brake_force": {
        "term": "Brake capability",
        "symbol": "N",
        "short": "Total force the brake system can apply at the tyre contact "
                 "patches at full pedal.",
        "detail": "The hydraulic and mechanical ceiling, before the tyres are "
                  "consulted. On any road car this deliberately exceeds what "
                  "the tyres can hold on dry asphalt, so the tyre is always the "
                  "limiting element and the driver can reach lock-up on any "
                  "surface. If this is set below the friction limit, the "
                  "brakes become the constraint and the vehicle can no longer "
                  "reach its potential deceleration.",
        "typical": "15-25 kN for a passenger car",
    },
    "abs_enabled": {
        "term": "Anti-lock braking",
        "symbol": "ABS",
        "short": "Releases and reapplies pressure to keep each wheel rolling "
                 "at its grip peak instead of locking.",
        "detail": "A locked wheel slides and delivers only the lower kinetic "
                  "friction, and it also loses all steering authority because a "
                  "skidding tyre cannot generate side force. ABS modulates "
                  "pressure to hold each wheel just below lock-up. In this "
                  "model ABS is idealised as holding peak μ exactly; a real "
                  "system cycles around the peak and gives up a few percent.",
        "typical": "Mandatory on new cars in most markets since the mid-2000s",
    },
    "drivetrain": {
        "term": "Driven axle",
        "symbol": "FWD / RWD / AWD",
        "short": "Which wheels receive engine torque.",
        "detail": "Only matters for acceleration, where tractive force is "
                  "capped at μ times the load on the driven wheels alone. "
                  "Accelerating transfers load rearward, so a rear-wheel-drive "
                  "car presses its driven tyres down as it launches while a "
                  "front-wheel-drive car unloads its own. All-wheel drive uses "
                  "the full vehicle weight and launches hardest.",
        "typical": "FWD is standard on economy cars; AWD launches best",
    },
    "final_drive": {
        "term": "Final drive ratio",
        "symbol": "i_final",
        "short": "Fixed gear reduction between gearbox output and the wheels.",
        "detail": "Multiplies every gear ratio equally. A numerically higher "
                  "final drive multiplies torque at the wheel for stronger "
                  "acceleration but raises engine rpm at cruise and lowers top "
                  "speed. It is the coarse adjustment; individual gear ratios "
                  "are the fine one.",
        "typical": "3.5-4.5 for a passenger car",
    },
    "gear_ratios": {
        "term": "Gear ratios",
        "symbol": "i_gear",
        "short": "Torque multiplication in each gear, from first to top.",
        "detail": "Each ratio trades force for speed. First gear multiplies "
                  "engine torque heavily for launch but runs out of road speed "
                  "quickly; top gear does the opposite. Plotting tractive "
                  "effort for every gear against road load shows why: the gears "
                  "form a staircase, and where the top gear's curve crosses the "
                  "road-load curve is the top speed.",
        "typical": "3.5 first down to 0.8 overdrive top",
    },
    "shift_rpm": {
        "term": "Shift point",
        "symbol": "rpm",
        "short": "Engine speed at which the next gear is selected.",
        "detail": "For fastest acceleration you shift where the tractive force "
                  "in the current gear falls to what the next gear would give "
                  "at the same road speed — usually a little past peak power, "
                  "not at peak torque. Shift too early and you sit below the "
                  "power band; too late and the engine is past its useful "
                  "range.",
        "typical": "6000-6500 rpm petrol · 4000-4500 rpm diesel",
    },

    # ------------------------------------------------------------- outputs
    "stopping_distance": {
        "term": "Stopping distance",
        "symbol": "m",
        "short": "Total ground covered from hazard to standstill, including "
                 "the reaction phase.",
        "detail": "The sum of reaction distance (v₀ × reaction time, travelled "
                  "at full speed with no braking) and braking distance. On the "
                  "bar at the top of the results, the hatched segment is "
                  "reaction and the solid segment is braking.",
        "typical": "About 45 m from 100 km/h on dry asphalt, no reaction delay",
    },
    "peak_decel_g": {
        "term": "Deceleration in g",
        "symbol": "g",
        "short": "Braking rate expressed as multiples of gravity, where "
                 "1 g = 9.81 m/s².",
        "detail": "A convenient unit because it maps straight onto grip: a stop "
                  "at 0.9 g means the tyres are generating 0.9 times the "
                  "vehicle's weight in horizontal force, so μ must be at least "
                  "0.9. It is also what an occupant feels — 1 g forward is the "
                  "sensation of being thrown against the belts.",
        "typical": "0.8-1.0 g hard stop on dry asphalt · 0.2 g on ice",
    },
    "efficiency_pct": {
        "term": "Brake efficiency",
        "symbol": "%",
        "short": "How close this stop comes to the shortest one physically "
                 "available under identical conditions.",
        "detail": "The reference is the same vehicle on the same road with "
                  "perfect brake balance, so drag, rolling resistance and "
                  "gradient are all accounted for on both sides. Anything below "
                  "100% is distance lost to the brake system, not to the road: "
                  "an axle locking, or a bias that saturates one end while the "
                  "other still has grip in reserve. The textbook v²/2μg figure "
                  "is shown separately and ignores those resistances, which is "
                  "why a real stop can beat it.",
        "typical": "100% with ABS · 75-85% with locked wheels",
    },
    "load_transfer": {
        "term": "Longitudinal load transfer",
        "symbol": "ΔN",
        "short": "Weight shifting from the rear axle to the front under "
                 "braking.",
        "detail": "Braking force acts at road level, inertia acts at the centre "
                  "of gravity higher up, and the offset between them creates a "
                  "pitching moment of m·a·h. Reacting it across the wheelbase L "
                  "adds m·a·h/L to the front axle and takes the same amount off "
                  "the rear. At 0.9 g a typical car moves 2-3 kN forward, which "
                  "is why the front brakes are so much larger and why the rear "
                  "can lock so easily.",
        "typical": "2-3 kN forward at 0.9 g on a 1500 kg car",
    },
    "tractive_effort": {
        "term": "Tractive effort",
        "symbol": "N",
        "short": "Forward force the driven tyres actually deliver to the road.",
        "detail": "Engine torque multiplied by the gear and final drive ratios, "
                  "divided by the rolling radius, reduced by driveline losses — "
                  "then capped by grip, since no tyre can push harder than μ "
                  "times the load it carries. In first gear on a slippery "
                  "surface the grip cap binds long before the engine does.",
        "typical": "Up to 9 kN in first gear on a 1500 kg car",
    },
    "road_load": {
        "term": "Road load",
        "symbol": "N",
        "short": "Total resistance the vehicle must overcome to hold a steady "
                 "speed.",
        "detail": "Rolling resistance plus aerodynamic drag, plus the gradient "
                  "term on a slope. Rolling resistance is near-constant while "
                  "drag rises with the square of speed, so the curve is flat at "
                  "low speed and steepens sharply. Top speed is where the top "
                  "gear's tractive effort curve meets it.",
        "typical": "Around 500 N at 100 km/h for a typical car",
    },
    "inertia_factor": {
        "term": "Rotating inertia factor",
        "symbol": "",
        "short": "Correction for the fact that wheels, discs and driveline "
                 "must be spun up or slowed too.",
        "detail": "Accelerating a car does not only accelerate its mass — it "
                  "also has to change the rotational speed of the wheels, "
                  "brake discs, gearbox and engine internals. Modelling that "
                  "properly needs each component's moment of inertia; the "
                  "standard shortcut is to inflate the vehicle mass by a few "
                  "percent, more in low gears where the engine spins fastest "
                  "relative to the road.",
        "typical": "1.05 in top gear · up to 1.3 in first",
    },
}


def entry(key: str) -> dict[str, str]:
    """Look up one term, with a safe fallback for keys not yet documented."""
    return GLOSSARY.get(key, {"term": key, "symbol": "", "short": "",
                              "detail": "", "typical": ""})


def help_text(key: str) -> str:
    """One-string version for Streamlit's help= tooltips."""
    e = entry(key)
    if not e["short"]:
        return ""
    parts = [e["short"]]
    if e["typical"]:
        parts.append(f"Typical: {e['typical']}.")
    return " ".join(parts)


def make_glossary_md(path: str = "GLOSSARY.md") -> str:
    """Write the full glossary out as Markdown for the repo."""
    lines = ["# Glossary",
             "",
             "Every term the simulator exposes, in plain language. Generated "
             "from `glossary.py` — edit there, not here.",
             ""]
    for key, e in GLOSSARY.items():
        head = f"## {e['term']}"
        if e["symbol"]:
            head += f" ({e['symbol']})"
        lines += [head, "", e["detail"], ""]
        if e["typical"]:
            lines += [f"*Typical values: {e['typical']}*", ""]
    text = "\n".join(lines)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return text


if __name__ == "__main__":
    make_glossary_md()
    print(f"Wrote GLOSSARY.md — {len(GLOSSARY)} terms")
