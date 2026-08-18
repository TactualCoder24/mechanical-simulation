# Vehicle Dynamics & Braking Simulation

A longitudinal vehicle dynamics simulator in Python. It computes braking
distance, stopping time, deceleration, axle load transfer, wheel lock-up,
traction limits and standing-start acceleration for a parameterised vehicle on
a parameterised road — and serves the whole model through an HTML form.

## Files

| File | What it does |
|---|---|
| `vehicle_dynamics.py` | Physics engine. `Vehicle`, `Road`, the force model, the braking and acceleration integrators, and the parameter-sweep helpers. No plotting, no UI. |
| `server.py` | Flask app. Serves the HTML form and three JSON endpoints that run the solver. |
| `templates/index.html` | The front end — every parameter as a form input, results and charts drawn on canvas. No JS framework, no chart library. |
| `analysis.py` | Runs seven parameter studies with Matplotlib and writes them to `figures/`. The offline deliverable. |
| `app.py` | Optional second front end in Streamlit, for one-click free hosting. |
| `glossary.py` | Plain-language definitions of every mechanical term, in one place. |
| `GLOSSARY.md` | Generated from `glossary.py` by `analysis.py`. Do not edit by hand. |
| `requirements.txt` | Dependencies for the Flask app only (flask, numpy, gunicorn) — what Render/Railway/Fly install. |
| `requirements-dev.txt` | Adds matplotlib and streamlit, for `analysis.py` and `app.py` locally. |
| `Procfile` | The gunicorn entry point for hosting. |

## How the HTML front end works

```
index.html  ──POST /api/simulate──►  server.py  ──►  vehicle_dynamics.py
   form fields as JSON                            integrates the stop
   ◄── metrics, time histories, table ──          returns arrays
```

Three endpoints, so the page is usable before the slow part finishes:

| Endpoint | Returns | Typical |
|---|---|---|
| `POST /api/simulate` | metrics, speed/distance/deceleration/load histories, distance table | ~1 s |
| `POST /api/compare` | the same stop across all six surfaces | ~0.4 s |
| `POST /api/sweeps` | five parameter-study curves, each a full re-integration | ~3 s |

The page posts to all three, renders the stop trace as soon as it lands, then
fills in the sweep charts when they arrive. Every incoming field is coerced and
clamped to a physical range in `FIELD_SPEC` before it reaches the solver, so a
hand-edited request cannot push the integrator somewhere it will not converge.

Inputs exposed on the form: surface preset or custom μ, sliding-to-peak friction
ratio, gradient, headwind, initial speed, driver reaction time, pedal effort,
mass, Cd, frontal area, Crr, wheelbase, CG height, static front weight
distribution, rolling radius, front brake bias, brake capability, ABS on/off,
driven axle, final drive, gear ratios and shift point.

## Built-in explanations

Every parameter and result has a definition attached, so the simulator can be
handed to someone who has not done a vehicle dynamics course. All three front
ends read from `glossary.py`, so the wording cannot drift apart:

- **HTML front end** — a `?` next to each input opens a short definition with
  typical values; the same button on each result card opens its definition
  underneath the row; a *What the terms mean* section at the foot of the page
  carries the full paragraph for all 29 terms, and the load-transfer and
  brake-bias charts link into it.
- **Streamlit** — the same text as hover tooltips, plus a glossary expander.
- **Repo** — `GLOSSARY.md`, regenerated whenever `analysis.py` runs.

Each entry answers three questions: what the quantity physically is, why it
moves the answer, and what a believable value looks like. Adding a parameter
means adding one entry to `GLOSSARY`; every front end picks it up.

## Model

Longitudinal equation of motion, explicit Euler:

```
m_eff · dv/dt = −F_brake − F_aero − F_roll − F_grade      (braking)
m_eff · dv/dt =  F_drive − F_aero − F_roll − F_grade      (acceleration)

F_aero  = ½ ρ Cd A (v + v_wind)²
F_roll  = Crr · m · g · cos θ
F_grade = m · g · sin θ
```

**Load transfer.** Normal load shifts forward under braking:

```
N_f = m·g·cos θ · wdf + m·a·h / L
N_r = m·g·cos θ · (1 − wdf) − m·a·h / L
```

**Per-axle friction clamping and lock-up.** Demanded force is split by the front
bias and each axle is capped at `μ·N`. An axle asked for more than it can hold
either rides its peak (ABS on) or slides at `0.75·μ·N` (ABS off, ratio
adjustable). That is what makes brake balance matter: with ABS the bias has a
flat optimum plateau, without it the distance jumps the moment an axle locks,
and the shortest stop sits just below the lock threshold. It is also why full
pedal is not the shortest stop on a car without ABS.

**Brake efficiency** is measured against a reference run of the same vehicle on
the same road with perfect brake balance — not against `v²/2μg`. The textbook
figure ignores drag, rolling resistance and gradient, so a simulated stop can
legitimately beat it, and a ratio that exceeds 100% is not a meaningful number.
Both are reported; the textbook value is labelled as such.

**Traction limit on drive.** Tractive force is
`T(rpm) · i_gear · i_final · η / r_wheel`, gear-selected for maximum force at
each speed, then clamped to `μ · N_driven` for the FWD / RWD / AWD case.

**Step size.** `auto_dt` scales the step to the expected stop duration, ~6000
steps for a single run and ~1200 for each sweep point, clamped to
[0.1 ms, 5 ms]. A fixed 1 kHz step makes a low-grip stop 10× more expensive
without improving it — deceleration is close to constant either way. Against a
1 kHz reference the distance error is under 0.05 m on a dry stop and 0.5 m on a
660 m ice stop, well inside the model's own accuracy.

Not modelled: slip-ratio tyre curves (ABS is idealised as holding peak μ),
lateral dynamics, brake fade, suspension compliance.

## Run it

```bash
pip install -r requirements.txt        # flask, numpy, gunicorn — enough for the web app

python server.py             # HTML front end at localhost:5000
python vehicle_dynamics.py   # console summary

pip install -r requirements-dev.txt    # adds matplotlib + streamlit
python analysis.py           # writes figures/*.png
streamlit run app.py         # the alternative front end
```

## Host it

**Flask version** — any host that runs a `Procfile`. On Render: new Web Service,
connect the repo, build `pip install -r requirements.txt`, start
`gunicorn server:app`. Railway and Fly work the same way.

```bash
git init && git add . && git commit -m "Vehicle dynamics simulator"
git remote add origin https://github.com/<you>/vehicle-dynamics-sim.git
git push -u origin main
```

**Streamlit version** — free and needs no config: push to GitHub, go to
`share.streamlit.io`, connect the repo, set the main file to `app.py`.

## Sample results — 1500 kg hatchback, dry asphalt (μ = 0.90)

| Speed (km/h) | Braking distance (m) | Stopping time (s) | Peak decel (g) |
|---|---|---|---|
| 40 | 7.2 | 1.30 | 0.87 |
| 60 | 16.2 | 1.95 | 0.88 |
| 80 | 28.8 | 2.59 | 0.88 |
| 100 | 44.7 | 3.23 | 0.89 |
| 120 | 64.1 | 3.87 | 0.90 |

0–100 km/h: 8.6 s. Top speed: 223 km/h. Switching ABS off at 100 km/h stretches
the stop to 59.1 m — 32% longer — and moves the optimum front bias from a flat
plateau to 53%.

## Studies produced by `analysis.py`

1. Speed, distance and deceleration traces across six surfaces
2. Braking distance vs initial speed, showing the v² relationship
3. Sensitivity to friction coefficient and to vehicle mass
4. Axle load transfer and brake-bias optimisation
5. Gradient effect on stopping distance
6. Engine speed-torque curve, tractive effort vs road load, gear-by-gear run
7. Lock-up penalty by surface, and why bias only matters once wheels lock

## Extending it

In rough order of value: a Pacejka or Burckhardt slip curve in place of the
peak-μ limit, a real ABS controller cycling around peak slip instead of the
idealised hold, brake temperature and fade, and a validation pass against
published manufacturer stopping distances.
