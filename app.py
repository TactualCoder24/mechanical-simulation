"""
app.py — web front end for the vehicle dynamics simulator.

Local:   streamlit run app.py
Hosted:  push this repo to GitHub, then deploy at share.streamlit.io
         (main file path: app.py)
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from glossary import GLOSSARY, help_text

from vehicle_dynamics import (
    Vehicle, Road, SURFACES, G,
    simulate_braking, simulate_acceleration, sweep, bias_study, best_bias,
    summary_table, top_speed,
)

# --------------------------------------------------------------------------
# Instrument-panel theme
# --------------------------------------------------------------------------
INK, PANEL, LINE = "#14161A", "#1C2026", "#2C323B"
AMBER, CYAN, TEXT, MUTED = "#E8B33C", "#4FC3D9", "#E9E6E0", "#7A828E"
TRACE = [AMBER, CYAN, "#E07A5F", "#8FBF6A", "#B39DDB", "#9AA3AF"]

st.set_page_config(page_title="Braking & Traction Bench",
                   page_icon="◑", layout="wide")

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@400;600&family=JetBrains+Mono:wght@400;600&display=swap');

.stApp {{ background:{INK}; color:{TEXT}; }}
section[data-testid="stSidebar"] {{ background:{PANEL}; border-right:1px solid {LINE}; }}
h1,h2,h3 {{ font-family:'Barlow Condensed',sans-serif; letter-spacing:.04em;
            text-transform:uppercase; color:{TEXT}; }}
h1 {{ font-size:2.6rem; font-weight:600; margin-bottom:0; }}
h2 {{ font-size:1.15rem; color:{MUTED}; border-bottom:1px solid {LINE};
      padding-bottom:.35rem; margin-top:2rem; }}
body, .stMarkdown, label, .stSlider, .stSelectbox {{
      font-family:'JetBrains Mono',monospace; font-size:.82rem; }}

.eyebrow {{ font-family:'JetBrains Mono',monospace; font-size:.7rem;
            letter-spacing:.22em; color:{AMBER}; text-transform:uppercase; }}

.readout {{ background:{PANEL}; border:1px solid {LINE}; border-left:2px solid {AMBER};
            padding:.7rem .9rem; }}
.readout .k {{ font-size:.62rem; letter-spacing:.16em; color:{MUTED};
               text-transform:uppercase; }}
.readout .v {{ font-family:'Barlow Condensed',sans-serif; font-size:2.1rem;
               font-weight:600; line-height:1.1; color:{TEXT}; }}
.readout .u {{ font-size:.75rem; color:{MUTED}; margin-left:.25rem; }}

.ruler {{ margin:.4rem 0 1.4rem 0; }}
.bar {{ height:26px; display:flex; border:1px solid {LINE}; background:{PANEL}; }}
.seg-react {{ background:repeating-linear-gradient(45deg,{MUTED} 0 4px,transparent 4px 8px); }}
.seg-brake {{ background:{AMBER}; }}
.ideal {{ height:26px; width:2px; background:{CYAN}; }}
.tick {{ font-size:.62rem; color:{MUTED}; letter-spacing:.1em; }}
.stDataFrame {{ font-family:'JetBrains Mono',monospace; }}
</style>
""", unsafe_allow_html=True)


def styled_axes(ax):
    ax.set_facecolor(PANEL)
    ax.grid(color=LINE, lw=.6)
    ax.tick_params(colors=MUTED, labelsize=7)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(LINE)
    ax.xaxis.label.set_color(MUTED)
    ax.yaxis.label.set_color(MUTED)
    ax.title.set_color(TEXT)
    ax.xaxis.label.set_size(8)
    ax.yaxis.label.set_size(8)
    ax.title.set_size(9)


def new_fig(ncols=1, h=3.1):
    fig, axes = plt.subplots(1, ncols, figsize=(5.6 * ncols, h))
    fig.patch.set_facecolor(INK)
    for ax in (axes if ncols > 1 else [axes]):
        styled_axes(ax)
    return fig, axes


def readout(col, label, value, unit=""):
    col.markdown(
        f'<div class="readout"><div class="k">{label}</div>'
        f'<div class="v">{value}<span class="u">{unit}</span></div></div>',
        unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="eyebrow">Test setup</div>', unsafe_allow_html=True)

    st.markdown("**Road**")
    surface = st.selectbox("Surface", list(SURFACES) + ["Custom"])
    mu = (st.slider("Friction coefficient μ", 0.05, 1.10, 0.90, 0.01,
                    help=help_text("mu"))
          if surface == "Custom" else SURFACES[surface])
    if surface != "Custom":
        st.caption(f"μ = {mu:.2f}")
    slide = st.slider("Sliding μ / peak μ", 0.45, 1.00, 0.75, 0.01,
                      help=help_text("mu_slide_ratio"))
    grade = st.slider("Gradient (%)", -15.0, 15.0, 0.0, 0.5,
                      help=help_text("grade_pct"))
    headwind = st.slider("Headwind (km/h)", -40.0, 40.0, 0.0, 5.0,
                         help=help_text("headwind_kph"))

    st.markdown("**Vehicle**")
    mass = st.slider("Mass incl. payload (kg)", 800, 3000, 1500, 25,
                     help=help_text("mass"))
    cd = st.slider("Drag coefficient Cd", 0.20, 0.60, 0.32, 0.01,
                   help=help_text("cd"))
    area = st.slider("Frontal area (m²)", 1.5, 4.0, 2.20, 0.05,
                     help=help_text("frontal_area"))
    crr = st.slider("Rolling resistance Crr", 0.006, 0.030, 0.012, 0.001,
                    format="%.3f", help=help_text("crr"))
    wdf = st.slider("Static front weight (%)", 40, 70, 60,
                    help=help_text("weight_dist_front")) / 100
    cgh = st.slider("CG height (m)", 0.35, 0.90, 0.55, 0.01,
                    help=help_text("cg_height"))
    wb = st.slider("Wheelbase (m)", 2.0, 3.6, 2.70, 0.05,
                   help=help_text("wheelbase"))
    bias = st.slider("Front brake bias (%)", 40, 90, 65,
                     help=help_text("brake_bias_front")) / 100
    drivetrain = st.selectbox("Drivetrain", ["fwd", "rwd", "awd"],
                            help=help_text("drivetrain"))
    abs_on = st.toggle("Anti-lock braking", value=True,
                       help=help_text("abs_enabled"))

    st.markdown("**Manoeuvre**")
    v0 = st.slider("Initial speed (km/h)", 20, 200, 100, 5,
                   help=help_text("v0_kph"))
    reaction = st.slider("Driver reaction time (s)", 0.0, 2.0, 0.0, 0.1,
                         help=help_text("reaction_time"))
    pedal = st.slider("Pedal effort (%)", 20, 100, 100, 5,
                      help=help_text("pedal")) / 100

veh = Vehicle(mass=mass, cd=cd, frontal_area=area, crr=crr,
              weight_dist_front=wdf, cg_height=cgh, wheelbase=wb,
              brake_bias_front=bias, drivetrain=drivetrain,
              abs_enabled=abs_on)
road = Road(name=surface, mu=mu, mu_slide_ratio=slide,
            grade_pct=grade, headwind_kph=headwind)

res = simulate_braking(veh, road, v0, reaction_time=reaction, pedal=pedal)

# --------------------------------------------------------------------------
# Header + signature ruler
# --------------------------------------------------------------------------
st.markdown('<div class="eyebrow">Longitudinal dynamics bench</div>',
            unsafe_allow_html=True)
st.markdown("# Braking &amp; traction")
st.caption(f"{v0} km/h stop · {surface} μ={mu:.2f} · {grade:+.1f}% grade · "
           f"{mass} kg · {int(bias*100)}% front bias · "
           f"ABS {'on' if abs_on else 'off'}")

total = res["stopping_distance"]
span = max(total, res["ideal_distance"]) * 1.08
react_pct = 100 * res["reaction_distance"] / span
brake_pct = 100 * res["braking_distance"] / span
ideal_pct = 100 * res["ideal_distance"] / span

st.markdown(f"""
<div class="ruler">
  <div class="bar">
    <div class="seg-react" style="width:{react_pct:.2f}%"></div>
    <div class="seg-brake" style="width:{brake_pct:.2f}%"></div>
    <div style="flex:1"></div>
  </div>
  <div style="position:relative;height:14px">
    <div style="position:absolute;left:{ideal_pct:.2f}%;top:-26px" class="ideal"></div>
    <span class="tick" style="position:absolute;left:0">0 m</span>
    <span class="tick" style="position:absolute;left:{ideal_pct:.2f}%;
          transform:translateX(-50%);color:{CYAN}">
          theoretical limit {res['ideal_distance']:.1f} m</span>
    <span class="tick" style="position:absolute;right:0">{span:.0f} m</span>
  </div>
</div>
""", unsafe_allow_html=True)

c = st.columns(5)
readout(c[0], "Stopping distance", f"{total:.1f}", "m")
readout(c[1], "Stopping time", f"{res['stopping_time']:.2f}", "s")
readout(c[2], "Peak deceleration", f"{res['peak_decel_g']:.2f}", "g")
readout(c[3], "Mean deceleration", f"{res['mean_decel_g']:.2f}", "g")
readout(c[4], "Brake efficiency",
        f"{100*res['ideal_distance']/max(res['braking_distance'],1e-6):.0f}", "%")

if not res["stopped"]:
    st.error("The vehicle does not come to rest within 60 s under these "
             "conditions. Grip, gradient or pedal effort is insufficient — "
             "the distance below is a lower bound.")

if res["any_lock"] and not abs_on:
    st.warning(f"At least one axle locks. A sliding tyre delivers less than a "
               f"rolling one, so this stop is "
               f"{100*res['braking_distance']/res['ideal_distance']-100:.0f}% "
               f"longer than the same car braking at the friction limit.")

# --------------------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs(
    ["Stop trace", "Parameter sweeps", "Load transfer & balance", "Powertrain"])

with tab1:
    st.markdown("## Time histories")
    fig, ax = new_fig(3)
    ax[0].plot(res["t"], res["v_kph"], color=AMBER, lw=1.6)
    ax[0].set(xlabel="Time (s)", ylabel="Speed (km/h)", title="Speed")
    ax[1].plot(res["t"], res["x"], color=CYAN, lw=1.6)
    ax[1].axhline(res["ideal_distance"], ls="--", lw=.9, color=MUTED)
    ax[1].set(xlabel="Time (s)", ylabel="Distance (m)", title="Distance")
    ax[2].plot(res["t"][1:], res["g"][1:], color=TRACE[2], lw=1.6)
    ax[2].set(xlabel="Time (s)", ylabel="Deceleration (g)", title="Deceleration")
    st.pyplot(fig, width="stretch")

    st.markdown("## Surface comparison at this speed")
    rows = []
    for name, m in SURFACES.items():
        r = simulate_braking(veh, Road(name, m, grade_pct=grade, headwind_kph=headwind),
                             v0, reaction_time=reaction, pedal=pedal)
        rows.append({"Surface": name, "μ": m,
                     "Stopping distance (m)": round(r["stopping_distance"], 1),
                     "Stopping time (s)": round(r["stopping_time"], 2),
                     "Peak decel (g)": round(r["peak_decel_g"], 2)})
    st.dataframe(rows, width="stretch", hide_index=True)

with tab2:
    st.markdown("## Speed and friction")
    speeds = np.linspace(20, 160, 20)
    fig, ax = new_fig(2, 3.3)
    for i, (name, m) in enumerate(SURFACES.items()):
        d = sweep(veh, Road(name, m, grade_pct=grade), "v0_kph", speeds,
                  pedal=pedal)
        ax[0].plot(speeds, d, color=TRACE[i % len(TRACE)], lw=1.4,
                   label=f"{name} ({m})")
    ax[0].set(xlabel="Initial speed (km/h)", ylabel="Braking distance (m)",
              title="Distance grows with the square of speed")
    ax[0].legend(fontsize=6, frameon=False, labelcolor=MUTED)

    mus = np.linspace(0.1, 1.05, 25)
    for i, s in enumerate((60, v0, 140)):
        d = sweep(veh, Road("", 0.9, grade_pct=grade), "mu", mus, v0_kph=s,
                  pedal=pedal)
        ax[1].plot(mus, d, color=TRACE[i], lw=1.4, label=f"{s} km/h")
    ax[1].axvline(mu, ls="--", lw=.9, color=MUTED)
    ax[1].set(xlabel="Friction coefficient μ", ylabel="Braking distance (m)",
              title="Distance vs available grip")
    ax[1].legend(fontsize=6, frameon=False, labelcolor=MUTED)
    st.pyplot(fig, width="stretch")

    st.markdown("## Mass and gradient")
    fig, ax = new_fig(2, 3.3)
    masses = np.linspace(800, 3000, 25)
    ax[0].plot(masses, sweep(veh, road, "mass", masses, v0, pedal=pedal),
           color=AMBER, lw=1.6)
    ax[0].axvline(mass, ls="--", lw=.9, color=MUTED)
    ax[0].set(xlabel="Mass (kg)", ylabel="Braking distance (m)",
              title="Load sensitivity")

    grades = np.linspace(-15, 15, 25)
    ax[1].plot(grades, sweep(veh, road, "grade_pct", grades, v0, pedal=pedal),
               color=CYAN, lw=1.6)
    ax[1].axvline(grade, ls="--", lw=.9, color=MUTED)
    ax[1].set(xlabel="Gradient (%)", ylabel="Braking distance (m)",
              title="Gradient sensitivity")
    st.pyplot(fig, width="stretch")

    st.markdown("## Distance table")
    st.dataframe(summary_table(veh, road, pedal=pedal), width="stretch",
                 hide_index=True)

with tab3:
    st.markdown("## Axle loads during the stop")
    fig, ax = new_fig(2, 3.3)
    t = res["t"][1:]
    ax[0].plot(t, res["n_front"] / 1000, color=AMBER, lw=1.5, label="Front")
    ax[0].plot(t, res["n_rear"] / 1000, color=CYAN, lw=1.5, label="Rear")
    ax[0].axhline(mass * G * wdf / 1000, ls="--", lw=.8, color=MUTED,
                  label="Static front")
    ax[0].set(xlabel="Time (s)", ylabel="Normal load (kN)",
              title="Longitudinal load transfer")
    ax[0].legend(fontsize=6, frameon=False, labelcolor=MUTED)

    biases, dists = bias_study(veh, road, v0, pedal=pedal)
    best = best_bias(biases, dists, veh.brake_bias_front)
    ax[1].plot(biases * 100, dists, color=AMBER, lw=1.6)
    ax[1].axvline(best * 100, ls="--", lw=1, color=CYAN)
    ax[1].axvline(bias * 100, ls=":", lw=1, color=MUTED)
    ax[1].set(xlabel="Front brake bias (%)", ylabel="Braking distance (m)",
              title=f"Optimum bias here: {best*100:.0f}% front")
    st.pyplot(fig, width="stretch")

    gain = res["braking_distance"] - float(np.min(dists))
    st.caption(f"Moving the bias from {bias*100:.0f}% to {best*100:.0f}% front "
               f"would recover about {gain:.1f} m on this surface. The optimum "
               f"shifts forward as μ rises, because more load transfers to the "
               f"front axle under harder braking.")

with tab4:
    st.markdown("## Speed, torque and tractive effort")
    acc = simulate_acceleration(veh, road, 180)
    rpm, kw = veh.power_curve()

    d = st.columns(4)
    fmt = lambda x: "—" if np.isnan(x) else f"{x:.2f}"
    readout(d[0], "0-60 km/h", fmt(acc["t_0_60kph"]), "s")
    readout(d[1], "0-100 km/h", fmt(acc["t_0_100kph"]), "s")
    readout(d[2], "Launch grip", f"{acc['launch_g']:.2f}", "g")
    readout(d[3], "Top speed", f"{top_speed(veh, road):.0f}", "km/h")

    fig, ax = new_fig(3)
    ax[0].plot(rpm, veh.engine_torque(rpm), color=AMBER, lw=1.6)
    axb = ax[0].twinx()
    axb.plot(rpm, kw, color=CYAN, lw=1.2, ls="--")
    axb.tick_params(colors=MUTED, labelsize=7)
    axb.set_ylabel("Power (kW)", color=CYAN, size=8)
    axb.grid(False)
    for s in ("top", "right"):
        axb.spines[s].set_color(LINE)
    ax[0].set(xlabel="Engine speed (rpm)", ylabel="Torque (Nm)",
              title="Engine speed-torque curve")

    for i, gr in enumerate(veh.gear_ratios):
        ratio = gr * veh.final_drive
        vmax = veh.shift_rpm * 2 * np.pi / 60 * veh.wheel_radius / ratio
        vv = np.linspace(1, vmax, 150)
        rp = vv / veh.wheel_radius * ratio * 60 / (2 * np.pi)
        f = veh.engine_torque(rp) * ratio * veh.driveline_efficiency / veh.wheel_radius
        ax[1].plot(vv * 3.6, f / 1000, color=TRACE[i % len(TRACE)], lw=1.2,
                   label=f"Gear {i+1}")
    vv = np.linspace(0, 250 / 3.6, 200)
    load = (0.5 * road.air_density * cd * area * vv ** 2 + crr * mass * G)
    ax[1].plot(vv * 3.6, load / 1000, color=TEXT, ls="--", lw=1.2, label="Road load")
    ax[1].set(xlabel="Speed (km/h)", ylabel="Tractive force (kN)",
              title="Tractive effort vs road load", xlim=(0, 250))
    ax[1].legend(fontsize=6, frameon=False, ncol=2, labelcolor=MUTED)

    ax[2].plot(acc["t"], acc["v_kph"], color=AMBER, lw=1.6)
    ax2b = ax[2].twinx()
    ax2b.step(acc["t"], acc["gear"], color=MUTED, lw=.9)
    ax2b.set_ylabel("Gear", color=MUTED, size=8)
    ax2b.tick_params(colors=MUTED, labelsize=7)
    ax2b.grid(False)
    ax[2].set(xlabel="Time (s)", ylabel="Speed (km/h)",
              title="Standing-start run")
    st.pyplot(fig, width="stretch")

st.markdown("---")
with st.expander("What the terms mean"):
    st.caption("Every quantity the model uses, in plain language — what it "
               "physically is, and why it changes the answer.")
    for key, e in GLOSSARY.items():
        head = f"**{e['term']}**"
        if e["symbol"]:
            head += f"  `{e['symbol']}`"
        st.markdown(f"{head}  \n{e['detail']}")
        if e["typical"]:
            st.caption(f"Typical: {e['typical']}")

st.caption("Explicit Euler integration at 1 kHz. Per-axle friction clamping, "
           "longitudinal load transfer, quadratic aerodynamic drag, rolling "
           "resistance and grade force. Tyre model is a peak-μ friction limit, "
           "so no slip-ratio or ABS modulation.")
