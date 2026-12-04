"""Physics calculators and interactive simulations.

Every engine receives ``(inputs, schema)`` where ``inputs`` is already coerced to the
schema's declared types, and returns a JSON-serialisable view model built with the
helpers in :mod:`app.engine.format`.
"""
import math

from ..engine import format as f

# --------------------------------------------------------------------------- #
# physical constants (SI)
# --------------------------------------------------------------------------- #
G = 6.674e-11                 # gravitational constant, m^3 kg^-1 s^-2
g0 = 9.80665                  # standard gravity, m s^-2
C_LIGHT = 299792458.0         # speed of light, m s^-1
H_PLANCK = 6.62607015e-34     # Planck constant, J s
K_BOLTZ = 1.380649e-23        # Boltzmann constant, J K^-1
R_GAS = 8.314462618           # molar gas constant, J mol^-1 K^-1
N_AVOGADRO = 6.02214076e23    # Avogadro constant, mol^-1
K_COULOMB = 8.9875517923e9    # Coulomb constant, N m^2 C^-2
E_CHARGE = 1.602176634e-19    # elementary charge, C


# --------------------------------------------------------------------------- #
# small formatting helpers
# --------------------------------------------------------------------------- #
def _sci(x, sig=4):
    """Compact significant-figure string (falls back to ``—`` for bad input)."""
    try:
        return "{:.{}g}".format(float(x), sig)
    except (TypeError, ValueError):
        return "—"


def _u(x, unit="", sig=4):
    s = _sci(x, sig)
    return "{} {}".format(s, unit).strip() if unit else s


def _series(n, lo, hi):
    """Return ``n+1`` evenly spaced values from ``lo`` to ``hi``."""
    if n <= 0:
        return [lo]
    return [lo + (hi - lo) * i / n for i in range(n + 1)]


def _labels(vals, sig=4):
    return [_sci(v, sig) for v in vals]


# --------------------------------------------------------------------------- #
# 1. kinematics — SUVAT
# --------------------------------------------------------------------------- #
def kinematics(inputs, schema):
    u = f.numval(inputs.get("u"), 0)
    a = f.numval(inputs.get("a"), 0)
    t = max(f.numval(inputs.get("t"), 0), 0)
    span = t if t > 0 else 1.0
    ts = _series(60, 0.0, span)
    vel = [round(u + a * ti, 5) for ti in ts]
    disp = [round(u * ti + 0.5 * a * ti * ti, 5) for ti in ts]
    v = u + a * t
    s = u * t + 0.5 * a * t * t
    v_from = math.sqrt(max(u * u + 2 * a * s, 0.0))
    avg = 0.5 * (u + v)
    rows = [[_sci(ts[i], 3), _sci(vel[i], 5), _sci(disp[i], 5)] for i in range(0, len(ts), 6)]
    return {
        "summary": f.summary("Final velocity", _u(v, "m/s"), "v = u + at", kind="text"),
        "cards": [
            f.card("Displacement", _u(s, "m"), "s = ut + ½at²", kind="text"),
            f.card("Average velocity", _u(avg, "m/s"), "(u + v) / 2", kind="text"),
            f.card("Acceleration", _u(a, "m/s²"), "constant", kind="text"),
        ],
        "stats": [
            f.stat("From v² = u² + 2as", _u(v_from, "m/s")),
            f.stat("Initial velocity", _u(u, "m/s")),
            f.stat("Elapsed time", _u(t, "s")),
        ],
        "chart": f.chart("line", _labels(ts, 3),
                         [{"label": "Velocity (m/s)", "data": vel},
                          {"label": "Displacement (m)", "data": disp}],
                         title="Motion over time", x_label="time (s)"),
        "tables": {"values": f.table(["t (s)", "v (m/s)", "s (m)"], rows, "Sampled SUVAT values")},
    }


# --------------------------------------------------------------------------- #
# 2. forces & momentum
# --------------------------------------------------------------------------- #
def forces_momentum(inputs, schema):
    m = max(f.numval(inputs.get("mass"), 1), 1e-9)
    force = f.numval(inputs.get("force"), 0)
    friction = f.numval(inputs.get("friction"), 0)
    u = f.numval(inputs.get("u"), 0)
    t = max(f.numval(inputs.get("t"), 0), 0)
    fnet = force - friction
    a = fnet / m
    v = u + a * t
    p = m * v
    impulse = fnet * t
    d = u * t + 0.5 * a * t * t
    span = t if t > 0 else 1.0
    ts = _series(60, 0.0, span)
    vel = [round(u + a * ti, 5) for ti in ts]
    mom = [round(m * (u + a * ti), 5) for ti in ts]
    return {
        "summary": f.summary("Net acceleration", _u(a, "m/s²"), "F_net = ma", kind="text"),
        "cards": [
            f.card("Net force", _u(fnet, "N"), "applied − friction", kind="text"),
            f.card("Final velocity", _u(v, "m/s"), "v = u + at", kind="text"),
            f.card("Momentum", _u(p, "kg·m/s"), "p = mv", kind="text"),
            f.card("Impulse", _u(impulse, "N·s"), "J = F_net·t", kind="text"),
        ],
        "stats": [
            f.stat("Mass", _u(m, "kg")),
            f.stat("Distance travelled", _u(d, "m")),
            f.stat("Final speed", _u(abs(v), "m/s")),
        ],
        "chart": f.chart("line", _labels(ts, 3),
                         [{"label": "Velocity (m/s)", "data": vel},
                          {"label": "Momentum (kg·m/s)", "data": mom}],
                         title="Velocity & momentum over time", x_label="time (s)"),
        "tables": {"values": f.table(["t (s)", "v (m/s)", "p (kg·m/s)"],
                                     [[_sci(ts[i], 3), _sci(vel[i], 5), _sci(mom[i], 5)] for i in range(0, len(ts), 6)],
                                     "Sampled values")},
    }


# --------------------------------------------------------------------------- #
# 3. work, energy & power
# --------------------------------------------------------------------------- #
def work_energy_power(inputs, schema):
    m = max(f.numval(inputs.get("mass"), 1), 1e-9)
    force = f.numval(inputs.get("force"), 0)
    d = f.numval(inputs.get("distance"), 0)
    theta = math.radians(f.numval(inputs.get("angle"), 0))
    t = max(f.numval(inputs.get("t"), 1), 1e-9)
    fx = force * math.cos(theta)
    work = fx * d
    power = work / t
    ke = max(work, 0.0)
    v = math.sqrt(2 * ke / m)
    a = fx / m
    ds = _series(50, 0.0, d if d != 0 else 1.0)
    cum = [round(fx * di, 5) for di in ds]
    return {
        "summary": f.summary("Work done", _u(work, "J"), "W = F·d·cosθ", kind="text"),
        "cards": [
            f.card("Average power", _u(power, "W"), "P = W / t", kind="text"),
            f.card("Final kinetic energy", _u(ke, "J"), "from rest", kind="text"),
            f.card("Final speed", _u(v, "m/s"), "v = √(2KE/m)", kind="text"),
        ],
        "stats": [
            f.stat("Effective force", _u(fx, "N")),
            f.stat("Acceleration", _u(a, "m/s²")),
            f.stat("Force angle", _u(f.numval(inputs.get("angle"), 0), "°")),
        ],
        "chart": f.chart("line", _labels(ds, 3),
                         [{"label": "Cumulative work (J)", "data": cum}],
                         title="Work as force moves the body", x_label="distance (m)"),
        "tables": {"values": f.table(["d (m)", "Work (J)"],
                                     [[_sci(ds[i], 3), _sci(cum[i], 5)] for i in range(0, len(ds), 5)],
                                     "Work–distance")},
    }


# --------------------------------------------------------------------------- #
# 4. gravitation
# --------------------------------------------------------------------------- #
def gravitation(inputs, schema):
    m1 = max(f.numval(inputs.get("mass1"), 1), 1e-9)
    m2 = f.numval(inputs.get("mass2"), 1)
    r = max(f.numval(inputs.get("radius"), 1), 1e-9)
    force = G * m1 * m2 / (r * r)
    a1 = force / m1
    a2 = force / m2 if m2 else 0.0
    pe = -G * m1 * m2 / r
    v_orb = math.sqrt(G * m1 / r)
    v_esc = math.sqrt(2 * G * m1 / r)
    period = 2 * math.pi * r / v_orb if v_orb else 0.0
    rs = _series(60, r, r * 4)
    fs = [G * m1 * m2 / (ri * ri) for ri in rs]
    return {
        "summary": f.summary("Gravitational force", _u(force, "N"), "F = Gm₁m₂/r²", kind="text"),
        "cards": [
            f.card("Orbital speed", _u(v_orb, "m/s"), "circular orbit", kind="text"),
            f.card("Escape speed", _u(v_esc, "m/s"), "√2 × orbital", kind="text"),
            f.card("Orbital period", _u(period, "s"), "T = 2πr / v", kind="text"),
        ],
        "stats": [
            f.stat("Acceleration of m₁", _u(a1, "m/s²")),
            f.stat("Acceleration of m₂", _u(a2, "m/s²")),
            f.stat("Potential energy", _u(pe, "J")),
        ],
        "chart": f.chart("line", _labels(rs, 3),
                         [{"label": "Force (N)", "data": [round(x, 6) for x in fs]}],
                         title="Inverse-square fall-off with distance", x_label="distance r (m)"),
        "tables": {"values": f.table(["r (m)", "F (N)"],
                                     [[_sci(rs[i], 4), _sci(fs[i], 5)] for i in range(0, len(rs), 6)],
                                     "Force vs distance")},
    }


# --------------------------------------------------------------------------- #
# 5. rotational motion
# --------------------------------------------------------------------------- #
def rotational_motion(inputs, schema):
    tau = f.numval(inputs.get("torque"), 0)
    inertia = max(f.numval(inputs.get("inertia"), 1), 1e-9)
    w0 = f.numval(inputs.get("omega0"), 0)
    t = max(f.numval(inputs.get("t"), 0), 0)
    radius = f.numval(inputs.get("radius"), 0)
    alpha = tau / inertia
    w = w0 + alpha * t
    theta = w0 * t + 0.5 * alpha * t * t
    ang_mom = inertia * w
    ke = 0.5 * inertia * w * w
    v_t = w * radius
    span = t if t > 0 else 1.0
    ts = _series(60, 0.0, span)
    om = [round(w0 + alpha * ti, 5) for ti in ts]
    th = [round(w0 * ti + 0.5 * alpha * ti * ti, 5) for ti in ts]
    return {
        "summary": f.summary("Angular acceleration", _u(alpha, "rad/s²"), "α = τ / I", kind="text"),
        "cards": [
            f.card("Final angular velocity", _u(w, "rad/s"), "ω = ω₀ + αt", kind="text"),
            f.card("Angle turned", _u(theta, "rad"), "θ = ω₀t + ½αt²", kind="text"),
            f.card("Rotational KE", _u(ke, "J"), "½Iω²", kind="text"),
            f.card("Angular momentum", _u(ang_mom, "kg·m²/s"), "L = Iω", kind="text"),
        ],
        "stats": [
            f.stat("Tangential speed", _u(v_t, "m/s")),
            f.stat("Moment of inertia", _u(inertia, "kg·m²")),
            f.stat("Torque", _u(tau, "N·m")),
        ],
        "chart": f.chart("line", _labels(ts, 3),
                         [{"label": "Angular velocity (rad/s)", "data": om},
                          {"label": "Angle (rad)", "data": th}],
                         title="Rotation over time", x_label="time (s)"),
        "tables": {"values": f.table(["t (s)", "ω (rad/s)", "θ (rad)"],
                                     [[_sci(ts[i], 3), _sci(om[i], 5), _sci(th[i], 5)] for i in range(0, len(ts), 6)],
                                     "Sampled rotation")},
    }


# --------------------------------------------------------------------------- #
# 6. statics & pressure
# --------------------------------------------------------------------------- #
def statics_pressure(inputs, schema):
    force = f.numval(inputs.get("force"), 0)
    area = max(f.numval(inputs.get("area"), 1), 1e-9)
    rho = f.numval(inputs.get("density"), 1000)
    volume = f.numval(inputs.get("volume"), 0)
    depth = max(f.numval(inputs.get("depth"), 0), 0)
    pressure = force / area
    buoyancy = rho * g0 * volume
    gauge = rho * g0 * depth
    absolute = gauge + 101325.0
    ds = _series(50, 0.0, depth if depth > 0 else 1.0)
    ps = [rho * g0 * di for di in ds]
    return {
        "summary": f.summary("Pressure", _u(pressure, "Pa"), "P = F / A", kind="text"),
        "cards": [
            f.card("Buoyant force", _u(buoyancy, "N"), "ρ·g·V", kind="text"),
            f.card("Gauge pressure at depth", _u(gauge, "Pa"), "ρ·g·h", kind="text"),
            f.card("Absolute pressure", _u(absolute, "Pa"), "gauge + 1 atm", kind="text"),
        ],
        "stats": [
            f.stat("Applied force", _u(force, "N")),
            f.stat("Area", _u(area, "m²")),
            f.stat("Fluid density", _u(rho, "kg/m³")),
        ],
        "chart": f.chart("line", _labels(ds, 3),
                         [{"label": "Gauge pressure (Pa)", "data": [round(x, 3) for x in ps]}],
                         title="Pressure rises linearly with depth", x_label="depth h (m)"),
        "tables": {"values": f.table(["h (m)", "P_gauge (Pa)"],
                                     [[_sci(ds[i], 3), _sci(ps[i], 5)] for i in range(0, len(ds), 5)],
                                     "Pressure vs depth")},
    }


# --------------------------------------------------------------------------- #
# 7. projectile & orbit simulator
# --------------------------------------------------------------------------- #
def projectile_orbit(inputs, schema):
    mode = inputs.get("mode", "projectile")
    if mode == "orbit":
        mass = max(f.numval(inputs.get("central_mass"), 5.972e24), 1e-9)
        r = max(f.numval(inputs.get("orbit_radius"), 7.0e6), 1e-9)
        v_orb = math.sqrt(G * mass / r)
        v_esc = math.sqrt(2 * G * mass / r)
        period = 2 * math.pi * r / v_orb if v_orb else 0.0
        rs = _series(60, r, r * 3)
        vs = [math.sqrt(G * mass / ri) for ri in rs]
        return {
            "summary": f.summary("Circular orbital speed", _u(v_orb, "m/s"), "v = √(GM/r)", kind="text"),
            "cards": [
                f.card("Orbital period", _u(period, "s"), "T = 2πr / v", kind="text"),
                f.card("Escape speed", _u(v_esc, "m/s"), "√2 × orbital", kind="text"),
                f.card("Specific orbital energy", _u(-G * mass / (2 * r), "J/kg"), "−GM / 2r", kind="text"),
            ],
            "stats": [
                f.stat("Central mass", _u(mass, "kg")),
                f.stat("Orbital radius", _u(r, "m")),
            ],
            "chart": f.chart("line", _labels(rs, 3),
                             [{"label": "Orbital speed (m/s)", "data": [round(x, 3) for x in vs]}],
                             title="Orbital speed vs radius", x_label="radius r (m)"),
            "tables": {"values": f.table(["r (m)", "v (m/s)"],
                                         [[_sci(rs[i], 4), _sci(vs[i], 5)] for i in range(0, len(rs), 6)],
                                         "Orbit sampling")},
        }

    v0 = f.numval(inputs.get("v0"), 0)
    angle = math.radians(f.numval(inputs.get("angle"), 45))
    h0 = f.numval(inputs.get("h0"), 0)
    g = max(f.numval(inputs.get("gravity"), g0), 1e-9)
    vx = v0 * math.cos(angle)
    vy = v0 * math.sin(angle)
    disc = vy * vy + 2 * g * max(h0, 0)
    tof = (vy + math.sqrt(max(disc, 0.0))) / g if g else 0.0
    span = tof if tof > 1e-9 else 1.0
    ts = _series(80, 0.0, span)
    xs = [vx * ti for ti in ts]
    ys = [h0 + vy * ti - 0.5 * g * ti * ti for ti in ts]
    max_h = h0 + vy * vy / (2 * g)
    rng = vx * tof
    return {
        "summary": f.summary("Horizontal range", _u(rng, "m"), "R = vₓ·t_flight", kind="text"),
        "cards": [
            f.card("Maximum height", _u(max_h, "m"), "apex", kind="text"),
            f.card("Time of flight", _u(tof, "s"), "until y = 0", kind="text"),
            f.card("Horizontal velocity", _u(vx, "m/s"), "constant", kind="text"),
            f.card("Vertical velocity", _u(vy, "m/s"), "at launch", kind="text"),
        ],
        "stats": [
            f.stat("Launch speed", _u(v0, "m/s")),
            f.stat("Launch angle", _u(f.numval(inputs.get("angle"), 45), "°")),
            f.stat("Launch height", _u(h0, "m")),
        ],
        "chart": f.chart("line", _labels(xs, 3),
                         [{"label": "Height y (m)", "data": [round(y, 4) for y in ys]}],
                         title="Projectile trajectory", x_label="horizontal distance (m)", y_label="height (m)"),
        "tables": {"trajectory": f.table(["x (m)", "y (m)"],
                                         [[_sci(xs[i], 4), _sci(ys[i], 4)] for i in range(0, len(xs), 8)],
                                         "Sampled trajectory")},
    }


# --------------------------------------------------------------------------- #
# 8. pendulum & spring simulator
# --------------------------------------------------------------------------- #
def pendulum_spring(inputs, schema):
    mode = inputs.get("mode", "pendulum")
    N = 120
    if mode == "spring":
        m = max(f.numval(inputs.get("mass"), 1), 1e-9)
        k = max(f.numval(inputs.get("spring"), 10), 1e-9)
        amp = f.numval(inputs.get("amplitude"), 0.1)
        omega = math.sqrt(k / m)
        period = 2 * math.pi / omega
        ts = _series(N, 0.0, 2 * period)
        disp = [amp * math.cos(omega * ti) for ti in ts]
        vmax = amp * omega
        energy = 0.5 * k * amp * amp
        label = "Displacement (m)"
        summary = f.summary("Period", _u(period, "s"), "T = 2π√(m/k)", kind="text")
        cards = [
            f.card("Angular frequency", _u(omega, "rad/s"), "ω = √(k/m)", kind="text"),
            f.card("Maximum speed", _u(vmax, "m/s"), "A·ω", kind="text"),
            f.card("Total energy", _u(energy, "J"), "½kA²", kind="text"),
        ]
    else:
        length = max(f.numval(inputs.get("length"), 1), 1e-9)
        g = max(f.numval(inputs.get("gravity"), g0), 1e-9)
        theta0 = math.radians(f.numval(inputs.get("angle0"), 15))
        period = 2 * math.pi * math.sqrt(length / g)
        omega = 2 * math.pi / period
        ts = _series(N, 0.0, 2 * period)
        disp = [theta0 * math.cos(omega * ti) for ti in ts]
        vmax = theta0 * math.sqrt(g * length)
        m = max(f.numval(inputs.get("mass"), 1), 1e-9)
        energy = m * g * length * (1 - math.cos(theta0))
        label = "Angle (rad)"
        summary = f.summary("Period", _u(period, "s"), "T = 2π√(L/g)", kind="text")
        cards = [
            f.card("Angular frequency", _u(omega, "rad/s"), "ω = 2π/T", kind="text"),
            f.card("Maximum bob speed", _u(vmax, "m/s"), "θ₀√(gL)", kind="text"),
            f.card("Mechanical energy", _u(energy, "J"), "mgh_max", kind="text"),
        ]
    return {
        "summary": summary,
        "cards": cards,
        "stats": [
            f.stat("Simulation span", _u(ts[-1], "s")),
            f.stat("Samples", str(len(ts))),
        ],
        "chart": f.chart("line", _labels(ts, 3),
                         [{"label": label, "data": [round(x, 6) for x in disp]}],
                         title="Simple harmonic motion", x_label="time (s)"),
        "tables": {"values": f.table(["t (s)", label],
                                     [[_sci(ts[i], 3), _sci(disp[i], 5)] for i in range(0, len(ts), 6)],
                                     "Sampled oscillation")},
    }


# --------------------------------------------------------------------------- #
# 9. electricity & magnetism
# --------------------------------------------------------------------------- #
def electricity_magnetism(inputs, schema):
    q = f.numval(inputs.get("charge"), 0)
    efield = f.numval(inputs.get("efield"), 0)
    bfield = f.numval(inputs.get("bfield"), 0)
    speed = f.numval(inputs.get("speed"), 0)
    angle = math.radians(f.numval(inputs.get("angle"), 90))
    q1 = f.numval(inputs.get("q1"), 0)
    q2 = f.numval(inputs.get("q2"), 0)
    r = max(f.numval(inputs.get("r"), 1), 1e-9)
    fe = q * efield
    fm = q * speed * bfield * math.sin(angle)
    fnet = math.sqrt(fe * fe + fm * fm)
    coulomb = K_COULOMB * q1 * q2 / (r * r)
    rs = _series(50, r, r * 4)
    cs = [K_COULOMB * q1 * q2 / (ri * ri) for ri in rs]
    return {
        "summary": f.summary("Lorentz force", _u(fnet, "N"), "√(F_E² + F_B²)", kind="text"),
        "cards": [
            f.card("Electric force", _u(fe, "N"), "F = qE", kind="text"),
            f.card("Magnetic force", _u(fm, "N"), "F = qvB·sinθ", kind="text"),
            f.card("Coulomb force", _u(coulomb, "N"), "kq₁q₂/r²", kind="text"),
        ],
        "stats": [
            f.stat("Charge", _u(q, "C")),
            f.stat("Electric field", _u(efield, "V/m")),
            f.stat("Magnetic field", _u(bfield, "T")),
        ],
        "chart": f.chart("line", _labels(rs, 3),
                         [{"label": "Coulomb force (N)", "data": [round(x, 6) for x in cs]}],
                         title="Coulomb force vs separation", x_label="separation r (m)"),
        "tables": {"values": f.table(["r (m)", "F (N)"],
                                     [[_sci(rs[i], 4), _sci(cs[i], 5)] for i in range(0, len(rs), 5)],
                                     "Inverse-square law")},
    }


# --------------------------------------------------------------------------- #
# 10. waves, sound & optics
# --------------------------------------------------------------------------- #
def waves_sound_optics(inputs, schema):
    wtype = inputs.get("wtype", "wave")
    freq = f.numval(inputs.get("frequency"), 440)
    wavelength = f.numval(inputs.get("wavelength"), 0.78)
    temp = f.numval(inputs.get("temperature"), 20)
    focal = f.numval(inputs.get("focal"), 0.5)
    obj = f.numval(inputs.get("object"), 1.0)
    cards = []
    stats = []
    if wtype == "sound":
        c_sound = 331.3 + 0.606 * temp
        lam = c_sound / freq if freq else 0.0
        summary = f.summary("Speed of sound", _u(c_sound, "m/s"), "v = 331.3 + 0.606·T", kind="text")
        cards = [
            f.card("Wavelength", _u(lam, "m"), "λ = v / f", kind="text"),
            f.card("Period", _u(1.0 / freq if freq else 0.0, "s"), "T = 1/f", kind="text"),
            f.card("Air temperature", _u(temp, "°C"), "", kind="text"),
        ]
    elif wtype == "lens":
        if focal and abs(1.0 / focal - 1.0 / obj) > 1e-12:
            image = 1.0 / (1.0 / focal - 1.0 / obj)
        else:
            image = float("inf")
        mag = -image / obj if obj else 0.0
        summary = f.summary("Image distance", _u(image, "m"), "1/v = 1/f − 1/u", kind="text")
        cards = [
            f.card("Magnification", _sci(mag), "m = −v/u", kind="text"),
            f.card("Focal length", _u(focal, "m"), "", kind="text"),
            f.card("Object distance", _u(obj, "m"), "", kind="text"),
        ]
    else:
        wave_speed = freq * wavelength
        summary = f.summary("Wave speed", _u(wave_speed, "m/s"), "v = f·λ", kind="text")
        cards = [
            f.card("Frequency", _u(freq, "Hz"), "", kind="text"),
            f.card("Wavelength", _u(wavelength, "m"), "", kind="text"),
            f.card("Period", _u(1.0 / freq if freq else 0.0, "s"), "T = 1/f", kind="text"),
        ]
    period = 1.0 / freq if freq else 1.0
    ts = _series(100, 0.0, 2 * period)
    ys = [math.sin(2 * math.pi * freq * ti) for ti in ts]
    return {
        "summary": summary,
        "cards": cards,
        "stats": stats,
        "chart": f.chart("line", _labels(ts, 3),
                         [{"label": "Amplitude", "data": [round(y, 4) for y in ys]}],
                         title="Waveform", x_label="time (s)"),
        "tables": {"values": f.table(["t (s)", "amplitude"],
                                     [[_sci(ts[i], 3), _sci(ys[i], 5)] for i in range(0, len(ts), 8)],
                                     "Sampled waveform")},
    }


# --------------------------------------------------------------------------- #
# 11. heat & thermodynamics
# --------------------------------------------------------------------------- #
def heat_thermodynamics(inputs, schema):
    mass = f.numval(inputs.get("mass"), 1)
    c_specific = f.numval(inputs.get("specific_heat"), 4186)
    dtemp = f.numval(inputs.get("dtemp"), 10)
    t_hot = max(f.numval(inputs.get("t_hot"), 500), 1e-9)
    t_cold = max(f.numval(inputs.get("t_cold"), 300), 0)
    heat = mass * c_specific * dtemp
    carnot = 1 - (t_cold / t_hot) if t_hot else 0.0
    work = heat * carnot
    cop = (t_cold / (t_hot - t_cold)) if t_hot > t_cold else 0.0
    dts = _series(50, 0.0, dtemp if dtemp != 0 else 1.0)
    qs = [mass * c_specific * d for d in dts]
    return {
        "summary": f.summary("Heat energy", _u(heat, "J"), "Q = mcΔT", kind="text"),
        "cards": [
            f.card("Carnot efficiency", _u(carnot * 100, "%"), "η = 1 − T_c/T_h", kind="text"),
            f.card("Maximum work", _u(work, "J"), "W = Q·η", kind="text"),
            f.card("Heat-pump COP", _u(cop), "T_c/(T_h − T_c)", kind="text"),
        ],
        "stats": [
            f.stat("Mass", _u(mass, "kg")),
            f.stat("Specific heat", _u(c_specific, "J/kg·K")),
            f.stat("Temperature change", _u(dtemp, "K")),
        ],
        "chart": f.chart("line", _labels(dts, 3),
                         [{"label": "Heat added (J)", "data": [round(x, 3) for x in qs]}],
                         title="Heat energy vs temperature change", x_label="ΔT (K)"),
        "tables": {"values": f.table(["ΔT (K)", "Q (J)"],
                                     [[_sci(dts[i], 3), _sci(qs[i], 5)] for i in range(0, len(dts), 5)],
                                     "Heat vs temperature")},
    }


# --------------------------------------------------------------------------- #
# 12. circuit builder simulator
# --------------------------------------------------------------------------- #
def circuit_builder(inputs, schema):
    voltage = f.numval(inputs.get("voltage"), 12)
    r1 = max(f.numval(inputs.get("r1"), 100), 1e-9)
    r2 = max(f.numval(inputs.get("r2"), 200), 1e-9)
    r3 = max(f.numval(inputs.get("r3"), 300), 1e-9)
    config = inputs.get("config", "series")
    if config == "parallel":
        req = 1.0 / (1.0 / r1 + 1.0 / r2 + 1.0 / r3)
        i_total = voltage / req
        i1 = voltage / r1
        i2 = voltage / r2
        i3 = voltage / r3
        rows = [["R1", _sci(r1), _sci(i1), _sci(voltage)],
                ["R2", _sci(r2), _sci(i2), _sci(voltage)],
                ["R3", _sci(r3), _sci(i3), _sci(voltage)]]
    else:
        req = r1 + r2 + r3
        i_total = voltage / req
        v1 = i_total * r1
        v2 = i_total * r2
        v3 = i_total * r3
        rows = [["R1", _sci(r1), _sci(i_total), _sci(v1)],
                ["R2", _sci(r2), _sci(i_total), _sci(v2)],
                ["R3", _sci(r3), _sci(i_total), _sci(v3)]]
    power = voltage * i_total
    vs = _series(50, 0.0, voltage * 2 if voltage else 1.0)
    is_ = [v / req for v in vs]
    return {
        "summary": f.summary("Equivalent resistance", _u(req, "Ω"), "{} circuit".format(config), kind="text"),
        "cards": [
            f.card("Total current", _u(i_total, "A"), "I = V / R_eq", kind="text"),
            f.card("Total power", _u(power, "W"), "P = V·I", kind="text"),
            f.card("Configuration", config.title(), "{} resistors".format(3), kind="text"),
        ],
        "stats": [
            f.stat("Supply voltage", _u(voltage, "V")),
            f.stat("R1", _u(r1, "Ω")),
            f.stat("R2", _u(r2, "Ω")),
            f.stat("R3", _u(r3, "Ω")),
        ],
        "chart": f.chart("line", _labels(vs, 3),
                         [{"label": "Current (A)", "data": [round(x, 6) for x in is_]}],
                         title="I–V characteristic", x_label="voltage (V)"),
        "tables": {"components": f.table(["Resistor", "R (Ω)", "I (A)", "V (V)"], rows, "Component breakdown")},
    }


# --------------------------------------------------------------------------- #
# 13. gas & particles simulator
# --------------------------------------------------------------------------- #
def gas_particles(inputs, schema):
    n = max(f.numval(inputs.get("moles"), 1), 1e-9)
    temp = max(f.numval(inputs.get("temperature"), 300), 1e-9)
    volume = max(f.numval(inputs.get("volume"), 0.024), 1e-12)
    molar_mass = max(f.numval(inputs.get("molar_mass"), 28.0), 1e-9)  # g/mol
    m_kg = molar_mass / 1000.0
    pressure = n * R_GAS * temp / volume
    avg_ke = 1.5 * K_BOLTZ * temp
    v_rms = math.sqrt(3 * R_GAS * temp / m_kg)
    v_mp = math.sqrt(2 * R_GAS * temp / m_kg)
    n_particles = n * N_AVOGADRO
    # Maxwell–Boltzmann speed distribution
    vmax = 2.5 * v_mp
    vs = _series(80, 0.0, vmax)
    coef = 4 * math.pi * (m_kg / (2 * math.pi * R_GAS * temp)) ** 1.5
    dist = [coef * (v * v) * math.exp(-m_kg * v * v / (2 * R_GAS * temp)) for v in vs]
    return {
        "summary": f.summary("Pressure", _u(pressure, "Pa"), "P = nRT / V", kind="text"),
        "cards": [
            f.card("RMS speed", _u(v_rms, "m/s"), "√(3RT/M)", kind="text"),
            f.card("Most probable speed", _u(v_mp, "m/s"), "√(2RT/M)", kind="text"),
            f.card("Average KE per molecule", _u(avg_ke, "J"), "3/2·kT", kind="text"),
            f.card("Number of molecules", _sci(n_particles), "N = n·N_A", kind="text"),
        ],
        "stats": [
            f.stat("Amount", _u(n, "mol")),
            f.stat("Temperature", _u(temp, "K")),
            f.stat("Volume", _u(volume, "m³")),
        ],
        "chart": f.chart("line", _labels(vs, 3),
                         [{"label": "Maxwell–Boltzmann distribution", "data": [round(x, 6) for x in dist]}],
                         title="Molecular speed distribution", x_label="speed (m/s)"),
        "tables": {"values": f.table(["v (m/s)", "relative count"],
                                     [[_sci(vs[i], 3), _sci(dist[i], 5)] for i in range(0, len(vs), 8)],
                                     "Speed distribution")},
    }


# --------------------------------------------------------------------------- #
# 14. modern physics
# --------------------------------------------------------------------------- #
def modern_physics(inputs, schema):
    wl_nm = max(f.numval(inputs.get("wavelength"), 500), 1e-12)
    wl = wl_nm * 1e-9
    work_ev = f.numval(inputs.get("work_function"), 2.0)
    mass = max(f.numval(inputs.get("mass"), 9.109e-31), 1e-40)
    speed = f.numval(inputs.get("velocity"), 1e6)
    energy = H_PLANCK * C_LIGHT / wl
    energy_ev = energy / E_CHARGE
    freq = C_LIGHT / wl
    threshold_wl = H_PLANCK * C_LIGHT / (work_ev * E_CHARGE) if work_ev > 0 else float("inf")
    ke_ev = energy_ev - work_ev
    ke = ke_ev * E_CHARGE
    stopping = ke_ev
    de_broglie = H_PLANCK / (mass * speed) if (mass * speed) else 0.0
    # photoelectron KE vs frequency
    fs = _series(60, 0.0, 2.5 * freq)
    kes = [(H_PLANCK * fi - work_ev * E_CHARGE) / E_CHARGE for fi in fs]
    return {
        "summary": f.summary("Photon energy", _u(energy_ev, "eV"), "E = hc / λ", kind="text"),
        "cards": [
            f.card("Photon energy (J)", _u(energy, "J"), "", kind="text"),
            f.card("Photoelectron KE", _u(ke_ev, "eV"), "E − φ", kind="text"),
            f.card("Stopping voltage", _u(stopping, "V"), "KE / e", kind="text"),
            f.card("Threshold wavelength", _u(threshold_wl * 1e9, "nm"), "hc / φ", kind="text"),
        ],
        "stats": [
            f.stat("Frequency", _u(freq, "Hz")),
            f.stat("de Broglie wavelength", _u(de_broglie, "m")),
            f.stat("Work function", _u(work_ev, "eV")),
        ],
        "chart": f.chart("line", _labels(fs, 3),
                         [{"label": "Photoelectron KE (eV)", "data": [round(x, 5) for x in kes]}],
                         title="Photoelectric effect", x_label="frequency (Hz)"),
        "tables": {"values": f.table(["f (Hz)", "KE (eV)"],
                                     [[_sci(fs[i], 3), _sci(kes[i], 5)] for i in range(0, len(fs), 6)],
                                     "KE vs frequency")},
    }


# --------------------------------------------------------------------------- #
# 15. relativity
# --------------------------------------------------------------------------- #
def relativity(inputs, schema):
    beta_pct = min(max(f.numval(inputs.get("beta_percent"), 50), 0.0), 99.9999)
    beta = beta_pct / 100.0
    mass = f.numval(inputs.get("mass"), 1)
    t0 = f.numval(inputs.get("proper_time"), 1)
    l0 = f.numval(inputs.get("proper_length"), 1)
    gamma = 1.0 / math.sqrt(max(1 - beta * beta, 1e-12))
    v = beta * C_LIGHT
    dilated = gamma * t0
    contracted = l0 / gamma
    rest_energy = mass * C_LIGHT * C_LIGHT
    kinetic = (gamma - 1) * rest_energy
    total = gamma * rest_energy
    momentum = gamma * mass * v
    betas = _series(60, 0.01, 0.999999)
    gammas = [1.0 / math.sqrt(max(1 - b * b, 1e-12)) for b in betas]
    return {
        "summary": f.summary("Lorentz factor γ", _sci(gamma), "1/√(1 − v²/c²)", kind="text"),
        "cards": [
            f.card("Time dilation", _u(dilated, "s"), "Δt = γ·Δt₀", kind="text"),
            f.card("Length contraction", _u(contracted, "m"), "L = L₀/γ", kind="text"),
            f.card("Relativistic KE", _u(kinetic, "J"), "(γ−1)mc²", kind="text"),
            f.card("Total energy", _u(total, "J"), "γmc²", kind="text"),
        ],
        "stats": [
            f.stat("Speed", _u(v, "m/s")),
            f.stat("Rest energy", _u(rest_energy, "J")),
            f.stat("Momentum", _u(momentum, "kg·m/s")),
        ],
        "chart": f.chart("line", [_sci(b * 100, 3) for b in betas],
                         [{"label": "γ", "data": [round(g, 4) for g in gammas]}],
                         title="Lorentz factor vs speed", x_label="β = v/c (%)"),
        "tables": {"values": f.table(["β (%)", "γ"],
                                     [[_sci(betas[i] * 100, 3), _sci(gammas[i], 5)] for i in range(0, len(betas), 6)],
                                     "γ vs β")},
    }


# --------------------------------------------------------------------------- #
# 16. radioactivity
# --------------------------------------------------------------------------- #
def radioactivity(inputs, schema):
    n0 = f.numval(inputs.get("initial"), 1000)
    half_life = max(f.numval(inputs.get("half_life"), 10), 1e-12)
    t = max(f.numval(inputs.get("time"), 0), 0)
    lam = math.log(2.0) / half_life
    remaining = n0 * math.exp(-lam * t)
    decayed = n0 - remaining
    activity = lam * remaining
    half_lives = t / half_life
    mean_life = 1.0 / lam
    span = max(t, 3 * half_life)
    ts = _series(100, 0.0, span)
    ns = [n0 * math.exp(-lam * ti) for ti in ts]
    return {
        "summary": f.summary("Remaining amount", _sci(remaining), "N = N₀·e^(−λt)", kind="text"),
        "cards": [
            f.card("Decayed amount", _sci(decayed), "", kind="text"),
            f.card("Decay constant λ", _u(lam, "s⁻¹"), "ln2 / T½", kind="text"),
            f.card("Activity", _u(activity, "Bq"), "A = λN", kind="text"),
            f.card("Mean lifetime", _u(mean_life, "s"), "τ = 1/λ", kind="text"),
        ],
        "stats": [
            f.stat("Initial amount", _sci(n0)),
            f.stat("Half-life", _u(half_life, "s")),
            f.stat("Elapsed half-lives", _sci(half_lives, 4)),
        ],
        "chart": f.chart("line", _labels(ts, 3),
                         [{"label": "Remaining nuclei", "data": [round(x, 4) for x in ns]}],
                         title="Radioactive decay curve", x_label="time (s)"),
        "tables": {"values": f.table(["t (s)", "N"],
                                     [[_sci(ts[i], 3), _sci(ns[i], 5)] for i in range(0, len(ts), 8)],
                                     "Decay sampling")},
    }


# --------------------------------------------------------------------------- #
# 17. radiation dose & shielding
# --------------------------------------------------------------------------- #
def radiation_dose(inputs, schema):
    i0 = f.numval(inputs.get("initial_dose"), 100)
    mu = max(f.numval(inputs.get("mu"), 0.15), 1e-12)
    thickness = max(f.numval(inputs.get("thickness"), 0), 0)
    intensity = i0 * math.exp(-mu * thickness)
    transmission = intensity / i0 if i0 else 0.0
    hvl = math.log(2.0) / mu
    tvl = math.log(10.0) / mu
    attenuation = 1 - transmission
    xs = _series(60, 0.0, thickness if thickness > 0 else 3 * hvl)
    is_ = [i0 * math.exp(-mu * x) for x in xs]
    return {
        "summary": f.summary("Transmitted intensity", _u(intensity), "I = I₀·e^(−μx)", kind="text"),
        "cards": [
            f.card("Attenuation", _u(attenuation * 100, "%"), "blocked by shield", kind="text"),
            f.card("Transmission", _u(transmission * 100, "%"), "I / I₀", kind="text"),
            f.card("Half-value layer", _u(hvl, "cm"), "ln2 / μ", kind="text"),
            f.card("Tenth-value layer", _u(tvl, "cm"), "ln10 / μ", kind="text"),
        ],
        "stats": [
            f.stat("Initial intensity", _u(i0)),
            f.stat("Attenuation coefficient", _u(mu, "cm⁻¹")),
            f.stat("Shield thickness", _u(thickness, "cm")),
        ],
        "chart": f.chart("line", _labels(xs, 3),
                         [{"label": "Intensity", "data": [round(x, 4) for x in is_]}],
                         title="Exponential attenuation", x_label="thickness x (cm)"),
        "tables": {"values": f.table(["x (cm)", "I"],
                                     [[_sci(xs[i], 3), _sci(is_[i], 5)] for i in range(0, len(xs), 6)],
                                     "Attenuation sampling")},
    }


# --------------------------------------------------------------------------- #
# 18. astrophysics
# --------------------------------------------------------------------------- #
def astrophysics(inputs, schema):
    mass = max(f.numval(inputs.get("mass"), 1.989e30), 1e-9)
    radius = max(f.numval(inputs.get("radius"), 6.957e8), 1e-9)
    orbit = max(f.numval(inputs.get("orbit_radius"), 1.496e11), 1e-9)
    g_surface = G * mass / (radius * radius)
    v_esc = math.sqrt(2 * G * mass / radius)
    v_orb = math.sqrt(G * mass / orbit)
    period = 2 * math.pi * orbit / v_orb if v_orb else 0.0
    schwarzschild = 2 * G * mass / (C_LIGHT * C_LIGHT)
    rs = _series(60, radius, radius * 10)
    vs = [math.sqrt(G * mass / ri) for ri in rs]
    return {
        "summary": f.summary("Orbital velocity", _u(v_orb, "m/s"), "v = √(GM/r)", kind="text"),
        "cards": [
            f.card("Surface gravity", _u(g_surface, "m/s²"), "GM/R²", kind="text"),
            f.card("Escape velocity", _u(v_esc, "m/s"), "√(2GM/R)", kind="text"),
            f.card("Orbital period", _u(period, "s"), "T = 2πr / v", kind="text"),
            f.card("Schwarzschild radius", _u(schwarzschild, "m"), "2GM/c²", kind="text"),
        ],
        "stats": [
            f.stat("Mass", _u(mass, "kg")),
            f.stat("Body radius", _u(radius, "m")),
            f.stat("Orbital radius", _u(orbit, "m")),
        ],
        "chart": f.chart("line", _labels(rs, 3),
                         [{"label": "Orbital speed (m/s)", "data": [round(x, 3) for x in vs]}],
                         title="Orbital speed vs radius", x_label="radius r (m)"),
        "tables": {"values": f.table(["r (m)", "v (m/s)"],
                                     [[_sci(rs[i], 4), _sci(vs[i], 5)] for i in range(0, len(rs), 6)],
                                     "Orbital sampling")},
    }


# --------------------------------------------------------------------------- #
# 19. measurement & errors
# --------------------------------------------------------------------------- #
def measurement_errors(inputs, schema):
    true = f.numval(inputs.get("true_value"), 1)
    measured = f.numval(inputs.get("measured"), 1)
    a = f.numval(inputs.get("value_a"), 1)
    ea = f.numval(inputs.get("err_a"), 0)
    b = f.numval(inputs.get("value_b"), 1)
    eb = f.numval(inputs.get("err_b"), 0)
    op = inputs.get("operation", "product")
    abs_error = measured - true
    pct_error = (abs_error / true * 100.0) if true else 0.0
    if op == "sum":
        abs_unc = math.sqrt((a * ea / 100.0) ** 2 + (b * eb / 100.0) ** 2)
        rel_unc = (abs_unc / (a + b) * 100.0) if (a + b) else 0.0
        combined = a + b
        formula = "δ(A+B) = √(δA² + δB²)"
    else:
        rel_unc = math.sqrt((ea / 100.0) ** 2 + (eb / 100.0) ** 2) * 100.0
        combined = a * b
        abs_unc = combined * rel_unc / 100.0
        formula = "δ(AB)/AB = √((δA/A)² + (δB/B)²)"
    return {
        "summary": f.summary("Percentage error", _u(pct_error, "%"), "|measured − true| / true", kind="text"),
        "cards": [
            f.card("Absolute error", _u(abs_error), "measured − true", kind="text"),
            f.card("Absolute uncertainty", _u(abs_unc), "propagated", kind="text"),
            f.card("Relative uncertainty", _u(rel_unc, "%"), formula, kind="text"),
            f.card("Combined value", _u(combined), "A {} B".format(op), kind="text"),
        ],
        "stats": [
            f.stat("True value", _u(true)),
            f.stat("Measured value", _u(measured)),
            f.stat("Relative error A", _u(ea, "%")),
            f.stat("Relative error B", _u(eb, "%")),
        ],
        "chart": f.chart("bar", ["% error", "rel. unc. A", "rel. unc. B"],
                         [{"label": "Percent", "data": [round(abs(pct_error), 4), round(ea, 4), round(eb, 4)]}],
                         title="Error contributions"),
        "tables": {"values": f.table(["Quantity", "Value"],
                                     [["True value", _sci(true)],
                                      ["Measured value", _sci(measured)],
                                      ["Absolute error", _sci(abs_error)],
                                      ["Percentage error", _sci(pct_error) + " %"],
                                      ["Combined uncertainty", _sci(abs_unc)]],
                                     "Error breakdown")},
    }


# --------------------------------------------------------------------------- #
# engine registry
# --------------------------------------------------------------------------- #
ENGINES = {
    "kinematics": kinematics,
    "forces_momentum": forces_momentum,
    "work_energy_power": work_energy_power,
    "gravitation": gravitation,
    "rotational_motion": rotational_motion,
    "statics_pressure": statics_pressure,
    "projectile_orbit": projectile_orbit,
    "pendulum_spring": pendulum_spring,
    "electricity_magnetism": electricity_magnetism,
    "waves_sound_optics": waves_sound_optics,
    "heat_thermodynamics": heat_thermodynamics,
    "circuit_builder": circuit_builder,
    "gas_particles": gas_particles,
    "modern_physics": modern_physics,
    "relativity": relativity,
    "radioactivity": radioactivity,
    "radiation_dose": radiation_dose,
    "astrophysics": astrophysics,
    "measurement_errors": measurement_errors,
}


# --------------------------------------------------------------------------- #
# schemas
# --------------------------------------------------------------------------- #
SCHEMAS = [
    {
        "slug": "kinematics-calculator", "engine": "kinematics", "category": "physics",
        "title": "Kinematics Calculator (SUVAT Equations)",
        "h1": "Kinematics Calculator",
        "description": "Solve the equations of motion for constant acceleration: final velocity, displacement and average velocity from u, a and t.",
        "keywords": "kinematics calculator, suvat, equations of motion, acceleration, displacement, velocity",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["All four SUVAT equations", "Velocity & displacement chart", "Works for free fall and braking"],
        "inputs": [
            {"id": "u", "label": "Initial velocity", "type": "number", "default": 0, "unit": "m/s", "min": -1000, "max": 1000, "step": 0.1, "slider": True},
            {"id": "a", "label": "Acceleration", "type": "number", "default": 2, "unit": "m/s²", "min": -100, "max": 100, "step": 0.1, "slider": True},
            {"id": "t", "label": "Time", "type": "number", "default": 5, "unit": "s", "min": 0, "max": 1000, "step": 0.1, "slider": True},
        ],
        "related": ["forces-momentum-calculator", "work-energy-power-calculator", "projectile-orbit-simulator"],
        "content": {
            "how_it_works": ["For constant acceleration the motion is fully described by the SUVAT relations. Given initial velocity, acceleration and time this tool evaluates the final velocity v = u + at and displacement s = ut + ½at²."],
            "formula": "v = u + at   |   s = ut + ½at²   |   v² = u² + 2as   |   s = (u+v)t/2",
            "how_to": ["Enter the starting velocity (0 for an object released from rest).", "Set the constant acceleration (9.80665 m/s² for free fall).", "Read the final velocity and displacement, and inspect the motion chart."],
            "faq": [
                {"q": "When do the SUVAT equations apply?", "a": "Only when acceleration is constant. For varying acceleration you must integrate or use the full Newtonian equations."},
                {"q": "Can acceleration be negative?", "a": "Yes. A negative value represents deceleration or motion in the opposite direction."},
            ],
        },
    },
    {
        "slug": "forces-momentum-calculator", "engine": "forces_momentum", "category": "physics",
        "title": "Force & Momentum Calculator (F = ma)",
        "h1": "Force & Momentum Calculator",
        "description": "Find net force, acceleration, velocity, momentum and impulse from mass, applied force, friction and time.",
        "keywords": "force calculator, f=ma, momentum, impulse, newton second law, friction",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Newton's second law F = ma", "Momentum and impulse", "Friction-adjusted net force"],
        "inputs": [
            {"id": "mass", "label": "Mass", "type": "number", "default": 10, "unit": "kg", "min": 0.001, "max": 1e6, "step": 0.1, "slider": True},
            {"id": "force", "label": "Applied force", "type": "number", "default": 50, "unit": "N", "min": -1e6, "max": 1e6, "step": 1, "slider": True},
            {"id": "friction", "label": "Friction / opposing force", "type": "number", "default": 10, "unit": "N", "min": 0, "max": 1e6, "step": 1},
            {"id": "u", "label": "Initial velocity", "type": "number", "default": 0, "unit": "m/s", "min": -1000, "max": 1000, "step": 0.1},
            {"id": "t", "label": "Time", "type": "number", "default": 5, "unit": "s", "min": 0, "max": 1000, "step": 0.1, "slider": True},
        ],
        "related": ["kinematics-calculator", "work-energy-power-calculator", "rotational-motion-calculator"],
        "content": {
            "how_it_works": ["The net force is the applied force minus friction. Newton's second law gives the acceleration a = F_net/m, from which velocity and momentum follow. Impulse is the change in momentum, J = F_net·t."],
            "formula": "F_net = ma   |   p = mv   |   J = F_net·t = Δp",
            "how_to": ["Enter the object's mass and the force pushing it.", "Subtract any friction or opposing force.", "Set the duration to see how velocity and momentum build up."],
            "faq": [
                {"q": "What is the difference between force and impulse?", "a": "Force is the push or pull (N). Impulse is force multiplied by the time it acts (N·s) and equals the change in momentum."},
                {"q": "How does friction affect the result?", "a": "Friction reduces the net force, so acceleration, velocity and momentum are all lower than in its absence."},
            ],
        },
    },
    {
        "slug": "work-energy-power-calculator", "engine": "work_energy_power", "category": "physics",
        "title": "Work, Energy & Power Calculator",
        "h1": "Work, Energy & Power Calculator",
        "description": "Compute work done by a force at an angle, average power, kinetic energy and final speed.",
        "keywords": "work calculator, energy, power, kinetic energy, joules, watts",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Work at an angle W = Fd·cosθ", "Power and kinetic energy", "Work–distance chart"],
        "inputs": [
            {"id": "mass", "label": "Mass", "type": "number", "default": 10, "unit": "kg", "min": 0.001, "max": 1e6, "step": 0.1, "slider": True},
            {"id": "force", "label": "Force", "type": "number", "default": 20, "unit": "N", "min": 0, "max": 1e6, "step": 1, "slider": True},
            {"id": "distance", "label": "Displacement", "type": "number", "default": 5, "unit": "m", "min": 0, "max": 1e6, "step": 0.5, "slider": True},
            {"id": "angle", "label": "Force angle to displacement", "type": "number", "default": 0, "unit": "°", "min": 0, "max": 180, "step": 1, "slider": True},
            {"id": "t", "label": "Time taken", "type": "number", "default": 2, "unit": "s", "min": 0.001, "max": 1e6, "step": 0.1},
        ],
        "related": ["forces-momentum-calculator", "kinematics-calculator", "heat-thermodynamics-calculator"],
        "content": {
            "how_it_works": ["Work is the component of force along the displacement: W = F·d·cosθ. Average power is work divided by time. If the body starts from rest and friction is ignored, the work done equals its kinetic energy."],
            "formula": "W = F·d·cosθ   |   P = W/t   |   KE = ½mv²",
            "how_to": ["Enter the force and how far it acts.", "Set the angle between force and motion (0° for a straight push).", "Add the time to obtain average power."],
            "faq": [
                {"q": "Can work be negative?", "a": "Yes. If the force opposes the displacement (angle above 90°), cosθ is negative and the work is negative, removing energy."},
                {"q": "What is a watt?", "a": "One watt is one joule per second, the rate of doing work."},
            ],
        },
    },
    {
        "slug": "gravitation-calculator", "engine": "gravitation", "category": "physics",
        "title": "Gravitation Calculator (Newton's Law of Gravity)",
        "h1": "Gravitation Calculator",
        "description": "Newtonian gravitational force, acceleration, orbital and escape speeds and gravitational potential energy.",
        "keywords": "gravity calculator, newton gravitation, orbital velocity, escape velocity, gravitational force",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["F = Gm₁m₂/r²", "Orbital & escape speed", "Inverse-square force chart"],
        "inputs": [
            {"id": "mass1", "label": "Mass 1 (central body)", "type": "number", "default": 5.972e24, "unit": "kg", "min": 1e-9, "max": 1e40, "step": 1e20},
            {"id": "mass2", "label": "Mass 2", "type": "number", "default": 1000, "unit": "kg", "min": 1e-9, "max": 1e40, "step": 100},
            {"id": "radius", "label": "Separation", "type": "number", "default": 7e6, "unit": "m", "min": 1, "max": 1e15, "step": 1000, "slider": True},
        ],
        "related": ["astrophysics-calculator", "projectile-orbit-simulator", "rotational-motion-calculator"],
        "content": {
            "how_it_works": ["Every pair of masses attracts with a force proportional to the product of the masses and inversely proportional to the square of the separation. For a small body orbiting a large one, the same law gives the circular orbital speed and the escape speed."],
            "formula": "F = G·m₁·m₂ / r²   |   v_orb = √(GM/r)   |   v_esc = √(2GM/r)",
            "how_to": ["Enter the two masses and the distance between their centres.", "For Earth use M = 5.972×10²⁴ kg and r ≈ 6.371×10⁶ m at the surface.", "Read the force, orbital speed and escape speed."],
            "faq": [
                {"q": "What is G?", "a": "The gravitational constant, 6.674×10⁻¹¹ m³ kg⁻¹ s⁻², one of the fundamental constants of nature."},
                {"q": "Why is escape speed √2 times the orbital speed?", "a": "Escaping requires enough kinetic energy to overcome the negative gravitational potential energy, which evaluates to a factor √2."},
            ],
        },
    },
    {
        "slug": "rotational-motion-calculator", "engine": "rotational_motion", "category": "physics",
        "title": "Rotational Motion Calculator (Torque & Inertia)",
        "h1": "Rotational Motion Calculator",
        "description": "Angular acceleration, final angular velocity, angle turned, angular momentum and rotational kinetic energy.",
        "keywords": "rotational motion, torque calculator, moment of inertia, angular momentum, rotational kinetic energy",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["τ = Iα and ω = ω₀ + αt", "Angular momentum and energy", "Rotation over time chart"],
        "inputs": [
            {"id": "torque", "label": "Torque", "type": "number", "default": 10, "unit": "N·m", "min": -1e6, "max": 1e6, "step": 0.5, "slider": True},
            {"id": "inertia", "label": "Moment of inertia", "type": "number", "default": 2, "unit": "kg·m²", "min": 0.0001, "max": 1e6, "step": 0.1, "slider": True},
            {"id": "omega0", "label": "Initial angular velocity", "type": "number", "default": 0, "unit": "rad/s", "min": -1000, "max": 1000, "step": 0.1},
            {"id": "t", "label": "Time", "type": "number", "default": 5, "unit": "s", "min": 0, "max": 1000, "step": 0.1, "slider": True},
            {"id": "radius", "label": "Radius (for tangential speed)", "type": "number", "default": 0.5, "unit": "m", "min": 0, "max": 1000, "step": 0.01},
        ],
        "related": ["forces-momentum-calculator", "gravitation-calculator", "work-energy-power-calculator"],
        "content": {
            "how_it_works": ["Torque produces angular acceleration α = τ/I, exactly as force produces linear acceleration. The angular equivalents of the SUVAT equations then give angular velocity and angle, and the kinetic energy is ½Iω²."],
            "formula": "α = τ/I   |   ω = ω₀ + αt   |   θ = ω₀t + ½αt²   |   L = Iω   |   KE = ½Iω²",
            "how_to": ["Enter the applied torque and the body's moment of inertia.", "Set the starting spin and the duration.", "Read angular velocity, angle turned and rotational energy."],
            "faq": [
                {"q": "What is moment of inertia?", "a": "The rotational analogue of mass. It depends on how the mass is distributed about the axis, e.g. ½MR² for a solid disc."},
                {"q": "Is angular momentum conserved?", "a": "Yes, when no external torque acts. A skater pulling in their arms reduces I and spins faster so L = Iω stays constant."},
            ],
        },
    },
    {
        "slug": "statics-pressure-calculator", "engine": "statics_pressure", "category": "physics",
        "title": "Pressure & Buoyancy Calculator",
        "h1": "Pressure & Buoyancy Calculator",
        "description": "Pressure from force and area, hydrostatic gauge pressure with depth and Archimedes buoyant force.",
        "keywords": "pressure calculator, buoyancy, archimedes, hydrostatic pressure, pascal",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["P = F/A", "Hydrostatic pressure ρgh", "Buoyant force ρgV"],
        "inputs": [
            {"id": "force", "label": "Force", "type": "number", "default": 100, "unit": "N", "min": 0, "max": 1e9, "step": 10, "slider": True},
            {"id": "area", "label": "Area", "type": "number", "default": 0.5, "unit": "m²", "min": 0.000001, "max": 1e6, "step": 0.1, "slider": True},
            {"id": "density", "label": "Fluid density", "type": "number", "default": 1000, "unit": "kg/m³", "min": 0, "max": 22000, "step": 10},
            {"id": "volume", "label": "Displaced volume", "type": "number", "default": 0.02, "unit": "m³", "min": 0, "max": 1e6, "step": 0.001},
            {"id": "depth", "label": "Depth", "type": "number", "default": 2, "unit": "m", "min": 0, "max": 11000, "step": 0.1, "slider": True},
        ],
        "related": ["heat-thermodynamics-calculator", "gas-particles-simulator", "forces-momentum-calculator"],
        "content": {
            "how_it_works": ["Pressure is force per unit area. In a fluid at rest the gauge pressure grows linearly with depth as ρgh due to the weight of the fluid above. Archimedes' principle states the buoyant force equals the weight of displaced fluid, ρgV."],
            "formula": "P = F/A   |   P_gauge = ρgh   |   F_buoy = ρgV",
            "how_to": ["Enter the force and the area it presses on for pressure.", "Set the fluid density (1000 kg/m³ for water).", "Add the submerged volume and depth for buoyancy and hydrostatic pressure."],
            "faq": [
                {"q": "What is the difference between gauge and absolute pressure?", "a": "Gauge pressure is measured relative to the atmosphere. Absolute pressure adds one atmosphere (101325 Pa)."},
                {"q": "Why do deep-sea vehicles need strong hulls?", "a": "Gauge pressure increases by about one atmosphere every 10 m of water, so at 10,000 m it exceeds 1000 atmospheres."},
            ],
        },
    },
    {
        "slug": "projectile-orbit-simulator", "engine": "projectile_orbit", "category": "physics",
        "title": "Projectile & Orbit Simulator",
        "h1": "Projectile & Orbit Simulator",
        "description": "Simulate projectile trajectories with range and apex, or circular orbits with speed and period.",
        "keywords": "projectile motion simulator, trajectory, range, orbit simulator, orbital period",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Sampled projectile trajectory", "Range, apex and flight time", "Circular orbit speed & period"],
        "inputs": [
            {"id": "mode", "label": "Simulation", "type": "radio", "default": "projectile", "options": ["projectile", "orbit"]},
            {"id": "v0", "label": "Launch speed", "type": "number", "default": 50, "unit": "m/s", "min": 0, "max": 10000, "step": 1, "slider": True},
            {"id": "angle", "label": "Launch angle", "type": "number", "default": 45, "unit": "°", "min": 0, "max": 90, "step": 1, "slider": True},
            {"id": "h0", "label": "Launch height", "type": "number", "default": 0, "unit": "m", "min": 0, "max": 100000, "step": 1},
            {"id": "gravity", "label": "Gravity", "type": "number", "default": 9.80665, "unit": "m/s²", "min": 0.001, "max": 100, "step": 0.001},
            {"id": "central_mass", "label": "Central mass (orbit)", "type": "number", "default": 5.972e24, "unit": "kg", "min": 1, "max": 1e40, "step": 1e20},
            {"id": "orbit_radius", "label": "Orbit radius", "type": "number", "default": 7e6, "unit": "m", "min": 1, "max": 1e15, "step": 1000},
        ],
        "related": ["kinematics-calculator", "gravitation-calculator", "astrophysics-calculator"],
        "content": {
            "how_it_works": ["In projectile mode the horizontal velocity is constant while gravity accelerates the body downward, producing a parabola. In orbit mode the circular orbital speed is set by the balance of gravity and centripetal acceleration."],
            "formula": "x = v₀cosθ·t   |   y = h₀ + v₀sinθ·t − ½gt²   |   R = v₀²sin2θ/g   |   v_orb = √(GM/r)",
            "how_to": ["Choose projectile or orbit simulation.", "For a projectile set the launch speed, angle and height.", "For an orbit set the central mass and orbital radius, then read speed and period."],
            "faq": [
                {"q": "What launch angle gives maximum range?", "a": "On level ground 45° gives the greatest range when air resistance is ignored."},
                {"q": "What keeps a satellite in orbit?", "a": "Its tangential speed is high enough that the curved fall of gravity matches the curvature of the Earth, so it keeps missing the ground."},
            ],
        },
    },
    {
        "slug": "pendulum-spring-simulator", "engine": "pendulum_spring", "category": "physics",
        "title": "Pendulum & Spring Simulator (SHM)",
        "h1": "Pendulum & Spring Simulator",
        "description": "Simulate simple harmonic motion for a pendulum or a mass on a spring, with period, frequency and energy.",
        "keywords": "pendulum calculator, spring simulator, simple harmonic motion, period, frequency",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Pendulum and spring modes", "Displacement–time chart", "Period, frequency and energy"],
        "inputs": [
            {"id": "mode", "label": "System", "type": "radio", "default": "pendulum", "options": ["pendulum", "spring"]},
            {"id": "length", "label": "Pendulum length", "type": "number", "default": 1, "unit": "m", "min": 0.001, "max": 1000, "step": 0.05, "slider": True},
            {"id": "gravity", "label": "Gravity", "type": "number", "default": 9.80665, "unit": "m/s²", "min": 0.001, "max": 100, "step": 0.001},
            {"id": "angle0", "label": "Release angle", "type": "number", "default": 15, "unit": "°", "min": 0, "max": 80, "step": 1, "slider": True},
            {"id": "mass", "label": "Mass / bob", "type": "number", "default": 1, "unit": "kg", "min": 0.001, "max": 1e6, "step": 0.1},
            {"id": "spring", "label": "Spring constant", "type": "number", "default": 10, "unit": "N/m", "min": 0.001, "max": 1e6, "step": 0.5},
            {"id": "amplitude", "label": "Spring amplitude", "type": "number", "default": 0.1, "unit": "m", "min": 0.0001, "max": 1000, "step": 0.01},
        ],
        "related": ["rotational-motion-calculator", "waves-sound-optics-calculator", "kinematics-calculator"],
        "content": {
            "how_it_works": ["A small-angle pendulum and a mass on a spring both obey simple harmonic motion. The restoring force is proportional to displacement, giving a sinusoidal motion with a fixed period independent of amplitude (for the pendulum, at small angles)."],
            "formula": "T_pendulum = 2π√(L/g)   |   T_spring = 2π√(m/k)   |   x(t) = A·cos(ωt)",
            "how_to": ["Choose pendulum or spring.", "For a pendulum set the length and release angle.", "For a spring set the mass, spring constant and amplitude."],
            "faq": [
                {"q": "Does the period depend on mass?", "a": "For a spring, yes: T = 2π√(m/k). For a simple pendulum the period is independent of the bob mass."},
                {"q": "Why does the small-angle approximation matter?", "a": "The exact pendulum period grows with amplitude; the simple formula is accurate to about 1% below 15°."},
            ],
        },
    },
    {
        "slug": "electricity-magnetism-calculator", "engine": "electricity_magnetism", "category": "physics",
        "title": "Electricity & Magnetism Calculator (Lorentz & Coulomb)",
        "h1": "Electricity & Magnetism Calculator",
        "description": "Electric force qE, magnetic force qvB and Coulomb force between charges, with the full Lorentz resultant.",
        "keywords": "electric force calculator, lorentz force, coulomb law, magnetic force, electromagnetism",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["F = qE and F = qvB·sinθ", "Coulomb's inverse-square law", "Combined Lorentz force"],
        "inputs": [
            {"id": "charge", "label": "Moving charge q", "type": "number", "default": 0.000001, "unit": "C", "min": -1, "max": 1, "step": 1e-6},
            {"id": "efield", "label": "Electric field E", "type": "number", "default": 1000, "unit": "V/m", "min": -1e9, "max": 1e9, "step": 10, "slider": True},
            {"id": "bfield", "label": "Magnetic field B", "type": "number", "default": 0.5, "unit": "T", "min": -100, "max": 100, "step": 0.1},
            {"id": "speed", "label": "Speed v", "type": "number", "default": 200, "unit": "m/s", "min": 0, "max": 3e8, "step": 10, "slider": True},
            {"id": "angle", "label": "Angle between v and B", "type": "number", "default": 90, "unit": "°", "min": 0, "max": 180, "step": 1},
            {"id": "q1", "label": "Coulomb charge 1", "type": "number", "default": 0.000001, "unit": "C", "min": -1, "max": 1, "step": 1e-6},
            {"id": "q2", "label": "Coulomb charge 2", "type": "number", "default": 0.000001, "unit": "C", "min": -1, "max": 1, "step": 1e-6},
            {"id": "r", "label": "Charge separation", "type": "number", "default": 0.1, "unit": "m", "min": 1e-6, "max": 1e6, "step": 0.01, "slider": True},
        ],
        "related": ["circuit-builder-simulator", "waves-sound-optics-calculator", "modern-physics-calculator"],
        "content": {
            "how_it_works": ["A charge in an electric field feels F = qE. When it moves through a magnetic field it also feels F = qvB·sinθ, perpendicular to both v and B. Two stationary charges attract or repel by Coulomb's inverse-square law."],
            "formula": "F_E = qE   |   F_B = qvB·sinθ   |   F_Coulomb = k·q₁q₂/r²   |   k = 8.988×10⁹ N·m²/C²",
            "how_to": ["Enter the moving charge and the electric and magnetic fields.", "Set the speed and the angle between velocity and field.", "Use the lower fields to evaluate the Coulomb force between two charges."],
            "faq": [
                {"q": "When is the magnetic force zero?", "a": "When the charge is at rest, or when it moves parallel to the magnetic field (θ = 0° or 180°)."},
                {"q": "What does the sign of q tell us?", "a": "Positive and negative charges feel forces in opposite directions, which is why opposite charges attract."},
            ],
        },
    },
    {
        "slug": "waves-sound-optics-calculator", "engine": "waves_sound_optics", "category": "physics",
        "title": "Waves, Sound & Optics Calculator",
        "h1": "Waves, Sound & Optics Calculator",
        "description": "Wave speed from frequency and wavelength, the temperature dependence of sound speed, and thin-lens image distance and magnification.",
        "keywords": "wave speed calculator, sound speed, wavelength, thin lens, magnification, optics",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["v = f·λ", "Sound speed vs temperature", "Thin-lens equation"],
        "inputs": [
            {"id": "wtype", "label": "Calculate", "type": "radio", "default": "wave", "options": ["wave", "sound", "lens"]},
            {"id": "frequency", "label": "Frequency", "type": "number", "default": 440, "unit": "Hz", "min": 0.001, "max": 1e12, "step": 1, "slider": True},
            {"id": "wavelength", "label": "Wavelength", "type": "number", "default": 0.78, "unit": "m", "min": 1e-12, "max": 1e9, "step": 0.01},
            {"id": "temperature", "label": "Air temperature", "type": "number", "default": 20, "unit": "°C", "min": -100, "max": 500, "step": 1, "slider": True},
            {"id": "focal", "label": "Lens focal length", "type": "number", "default": 0.5, "unit": "m", "min": 0.0001, "max": 1000, "step": 0.05},
            {"id": "object", "label": "Object distance", "type": "number", "default": 1, "unit": "m", "min": 0.0001, "max": 1000, "step": 0.05},
        ],
        "related": ["pendulum-spring-simulator", "modern-physics-calculator", "electricity-magnetism-calculator"],
        "content": {
            "how_it_works": ["Every wave obeys v = f·λ, so frequency, wavelength and speed are linked. The speed of sound in air rises with temperature. A thin lens forms an image whose position and size follow the lens equation and the magnification relation."],
            "formula": "v = f·λ   |   v_sound = 331.3 + 0.606·T   |   1/v = 1/f − 1/u   |   m = −v/u",
            "how_to": ["Pick wave, sound or lens.", "For a wave enter the frequency and wavelength.", "For a lens enter the focal length and object distance to locate the image."],
            "faq": [
                {"q": "Why does sound travel faster in warm air?", "a": "Warmer molecules move faster and pass on compressions more quickly; the speed rises by about 0.6 m/s per °C."},
                {"q": "What does a negative image distance mean?", "a": "In the sign convention used here, it indicates a virtual image on the same side of the lens as the object."},
            ],
        },
    },
    {
        "slug": "heat-thermodynamics-calculator", "engine": "heat_thermodynamics", "category": "physics",
        "title": "Heat & Thermodynamics Calculator (Calorimetry & Carnot)",
        "h1": "Heat & Thermodynamics Calculator",
        "description": "Sensible heat Q = mcΔT and the Carnot efficiency limit for a heat engine between two reservoirs.",
        "keywords": "heat calculator, calorimetry, specific heat, carnot efficiency, thermodynamics, heat engine",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Q = mcΔT", "Carnot efficiency", "Heat-pump COP"],
        "inputs": [
            {"id": "mass", "label": "Mass", "type": "number", "default": 2, "unit": "kg", "min": 0.001, "max": 1e9, "step": 0.1, "slider": True},
            {"id": "specific_heat", "label": "Specific heat capacity", "type": "number", "default": 4186, "unit": "J/kg·K", "min": 0, "max": 1e7, "step": 10},
            {"id": "dtemp", "label": "Temperature change", "type": "number", "default": 50, "unit": "K", "min": -10000, "max": 10000, "step": 1, "slider": True},
            {"id": "t_hot", "label": "Hot reservoir", "type": "number", "default": 500, "unit": "K", "min": 1, "max": 1e6, "step": 1},
            {"id": "t_cold", "label": "Cold reservoir", "type": "number", "default": 300, "unit": "K", "min": 0, "max": 1e6, "step": 1},
        ],
        "related": ["gas-particles-simulator", "statics-pressure-calculator", "work-energy-power-calculator"],
        "content": {
            "how_it_works": ["Heating a body by ΔT requires energy Q = mcΔT where c is its specific heat capacity. A heat engine working between two reservoirs cannot exceed the Carnot efficiency, set purely by the absolute temperatures."],
            "formula": "Q = mcΔT   |   η_Carnot = 1 − T_cold/T_hot   |   COP_heatpump = T_cold/(T_hot − T_cold)",
            "how_to": ["Enter the mass and specific heat of the substance (4186 J/kg·K for water).", "Set the temperature change to get the heat energy.", "Use absolute temperatures for the Carnot efficiency of a heat engine."],
            "faq": [
                {"q": "Why must temperatures be absolute?", "a": "Efficiency depends on the ratio of temperatures; using degrees Celsius would give wrong (sometimes negative) answers."},
                {"q": "Can a real engine reach Carnot efficiency?", "a": "No. Real engines have friction, heat leaks and irreversible processes, so they always fall short of the Carnot limit."},
            ],
        },
    },
    {
        "slug": "circuit-builder-simulator", "engine": "circuit_builder", "category": "physics",
        "title": "Circuit Builder Simulator (Series & Parallel)",
        "h1": "Circuit Builder Simulator",
        "description": "Equivalent resistance, current, power and per-component voltage or current for three resistors in series or parallel.",
        "keywords": "circuit simulator, series parallel resistors, equivalent resistance, ohm law, power",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Series & parallel networks", "Equivalent resistance and power", "I–V characteristic chart"],
        "inputs": [
            {"id": "voltage", "label": "Supply voltage", "type": "number", "default": 12, "unit": "V", "min": 0, "max": 10000, "step": 0.5, "slider": True},
            {"id": "config", "label": "Configuration", "type": "radio", "default": "series", "options": ["series", "parallel"]},
            {"id": "r1", "label": "Resistance R1", "type": "number", "default": 100, "unit": "Ω", "min": 0.001, "max": 1e9, "step": 1, "slider": True},
            {"id": "r2", "label": "Resistance R2", "type": "number", "default": 200, "unit": "Ω", "min": 0.001, "max": 1e9, "step": 1},
            {"id": "r3", "label": "Resistance R3", "type": "number", "default": 300, "unit": "Ω", "min": 0.001, "max": 1e9, "step": 1},
        ],
        "related": ["electricity-magnetism-calculator", "work-energy-power-calculator", "waves-sound-optics-calculator"],
        "content": {
            "how_it_works": ["In a series circuit resistances add and the same current flows through each resistor. In parallel the reciprocals add and each branch sees the full supply voltage. Ohm's law then gives the currents and the power dissipated."],
            "formula": "R_series = R₁+R₂+R₃   |   1/R_parallel = 1/R₁+1/R₂+1/R₃   |   V = IR   |   P = VI",
            "how_to": ["Enter the supply voltage and choose series or parallel.", "Set the three resistances.", "Read the equivalent resistance, total current and component-by-component values."],
            "faq": [
                {"q": "Which configuration draws more current?", "a": "Parallel, because the equivalent resistance is lower than any single branch, so I = V/R is higher."},
                {"q": "How is power distributed in series?", "a": "The largest resistor dissipates the most power, since P = I²R with the same current through each."},
            ],
        },
    },
    {
        "slug": "gas-particles-simulator", "engine": "gas_particles", "category": "physics",
        "title": "Ideal Gas & Particles Simulator",
        "h1": "Ideal Gas & Particles Simulator",
        "description": "Ideal-gas pressure, root-mean-square speed and a Maxwell–Boltzmann molecular speed distribution.",
        "keywords": "ideal gas calculator, kinetic theory, rms speed, maxwell boltzmann, pressure volume temperature",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["PV = nRT", "RMS and most-probable speeds", "Maxwell–Boltzmann distribution"],
        "inputs": [
            {"id": "moles", "label": "Amount of gas", "type": "number", "default": 1, "unit": "mol", "min": 0.000001, "max": 1e6, "step": 0.1, "slider": True},
            {"id": "temperature", "label": "Temperature", "type": "number", "default": 300, "unit": "K", "min": 0.001, "max": 100000, "step": 1, "slider": True},
            {"id": "volume", "label": "Volume", "type": "number", "default": 0.024, "unit": "m³", "min": 1e-12, "max": 1e9, "step": 0.001, "slider": True},
            {"id": "molar_mass", "label": "Molar mass", "type": "number", "default": 28, "unit": "g/mol", "min": 0.001, "max": 1000, "step": 1},
        ],
        "related": ["heat-thermodynamics-calculator", "statics-pressure-calculator", "modern-physics-calculator"],
        "content": {
            "how_it_works": ["An ideal gas obeys PV = nRT. The molecules carry kinetic energy that depends only on temperature, giving a root-mean-square speed of √(3RT/M). Their speeds are spread over the Maxwell–Boltzmann distribution, shown in the chart."],
            "formula": "PV = nRT   |   v_rms = √(3RT/M)   |   KE_avg = 3/2·kT",
            "how_to": ["Enter the amount of gas, its temperature and the volume.", "Set the molar mass (28 g/mol for nitrogen, 32 for oxygen).", "Read the pressure, rms speed and molecular distribution."],
            "faq": [
                {"q": "What is R?", "a": "The molar gas constant, 8.314 J mol⁻¹ K⁻¹."},
                {"q": "Do lighter molecules move faster?", "a": "Yes. At a given temperature, lighter molecules have a higher rms speed because v_rms ∝ 1/√M."},
            ],
        },
    },
    {
        "slug": "modern-physics-calculator", "engine": "modern_physics", "category": "physics",
        "title": "Modern Physics Calculator (Photoelectric & de Broglie)",
        "h1": "Modern Physics Calculator",
        "description": "Photon energy, photoelectric stopping voltage and de Broglie wavelength from wavelength, work function and particle speed.",
        "keywords": "photon energy calculator, photoelectric effect, de broglie wavelength, work function, quantum physics",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Photon energy E = hc/λ", "Photoelectric threshold & stopping voltage", "de Broglie wavelength h/p"],
        "inputs": [
            {"id": "wavelength", "label": "Photon wavelength", "type": "number", "default": 500, "unit": "nm", "min": 0.001, "max": 1e9, "step": 1, "slider": True},
            {"id": "work_function", "label": "Work function", "type": "number", "default": 2, "unit": "eV", "min": 0, "max": 1000, "step": 0.1, "slider": True},
            {"id": "mass", "label": "Particle mass", "type": "number", "default": 9.109e-31, "unit": "kg", "min": 1e-40, "max": 1, "step": 1e-31},
            {"id": "velocity", "label": "Particle speed", "type": "number", "default": 1000000, "unit": "m/s", "min": 0, "max": 3e8, "step": 1000},
        ],
        "related": ["relativity-calculator", "radioactivity-calculator", "waves-sound-optics-calculator"],
        "content": {
            "how_it_works": ["A photon carries energy hc/λ. In the photoelectric effect this energy must exceed the metal's work function before electrons are emitted; the surplus becomes their kinetic energy. Any particle with momentum p has a de Broglie wavelength h/p."],
            "formula": "E = hc/λ   |   KE_max = hf − φ   |   λ_threshold = hc/φ   |   λ_dB = h/p",
            "how_to": ["Enter the photon wavelength and the metal work function.", "Read the photon energy, threshold wavelength and stopping voltage.", "Enter a particle mass and speed for its de Broglie wavelength."],
            "faq": [
                {"q": "What is the photoelectric threshold?", "a": "The maximum wavelength (minimum frequency) that still has enough energy per photon to free an electron."},
                {"q": "Why is de Broglie wavelength important?", "a": "It shows that matter behaves as a wave, which explains electron diffraction and the design of electron microscopes."},
            ],
        },
    },
    {
        "slug": "relativity-calculator", "engine": "relativity", "category": "physics",
        "title": "Special Relativity Calculator (Time Dilation & E = mc²)",
        "h1": "Special Relativity Calculator",
        "description": "Lorentz factor, time dilation, length contraction and relativistic kinetic energy from a fraction of the speed of light.",
        "keywords": "special relativity calculator, lorentz factor, time dilation, length contraction, e=mc2",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Lorentz factor γ", "Time dilation & length contraction", "Relativistic energy and momentum"],
        "inputs": [
            {"id": "beta_percent", "label": "Speed (as % of c)", "type": "number", "default": 50, "unit": "%", "min": 0, "max": 99.9999, "step": 0.1, "slider": True},
            {"id": "mass", "label": "Rest mass", "type": "number", "default": 1, "unit": "kg", "min": 1e-30, "max": 1e30, "step": 0.1},
            {"id": "proper_time", "label": "Proper time", "type": "number", "default": 1, "unit": "s", "min": 0, "max": 1e12, "step": 0.1},
            {"id": "proper_length", "label": "Proper length", "type": "number", "default": 1, "unit": "m", "min": 0, "max": 1e12, "step": 0.1},
        ],
        "related": ["modern-physics-calculator", "radioactivity-calculator", "astrophysics-calculator"],
        "content": {
            "how_it_works": ["At relativistic speeds the Lorentz factor γ = 1/√(1 − v²/c²) grows without bound. Moving clocks tick slower by a factor γ, moving lengths contract by 1/γ, and the kinetic energy includes the extra rest-energy term."],
            "formula": "γ = 1/√(1 − v²/c²)   |   Δt = γ·Δt₀   |   L = L₀/γ   |   E = γmc²   |   KE = (γ−1)mc²",
            "how_to": ["Set the speed as a percentage of the speed of light.", "Enter the rest mass and the proper time or length.", "Read the dilated time, contracted length and relativistic energy."],
            "faq": [
                {"q": "Can anything reach the speed of light?", "a": "No. As v approaches c, γ and the required energy tend to infinity, so only massless particles such as photons travel at c."},
                {"q": "What is rest energy?", "a": "E = mc², the energy locked up in a stationary mass, released in nuclear reactions."},
            ],
        },
    },
    {
        "slug": "radioactivity-calculator", "engine": "radioactivity", "category": "physics",
        "title": "Radioactive Decay Calculator",
        "h1": "Radioactive Decay Calculator",
        "description": "Remaining nuclei, activity, decay constant and mean lifetime from half-life and elapsed time.",
        "keywords": "radioactive decay calculator, half life, decay constant, activity, becquerel",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["N = N₀e^(−λt)", "Activity A = λN", "Decay curve chart"],
        "inputs": [
            {"id": "initial", "label": "Initial amount", "type": "number", "default": 1000, "unit": "", "min": 0, "max": 1e30, "step": 1, "slider": True},
            {"id": "half_life", "label": "Half-life", "type": "number", "default": 10, "unit": "s", "min": 1e-9, "max": 1e30, "step": 1, "slider": True},
            {"id": "time", "label": "Elapsed time", "type": "number", "default": 30, "unit": "s", "min": 0, "max": 1e30, "step": 1, "slider": True},
        ],
        "related": ["radiation-dose-shielding-calculator", "modern-physics-calculator", "astrophysics-calculator"],
        "content": {
            "how_it_works": ["Radioactive decay is a random process whose rate is proportional to the number of undecayed nuclei. This gives an exponential decay with a fixed half-life, the time for half the nuclei to decay."],
            "formula": "N = N₀·e^(−λt)   |   λ = ln2 / T½   |   A = λN   |   τ = 1/λ",
            "how_to": ["Enter the starting number of nuclei and the half-life.", "Set the elapsed time.", "Read the remaining amount, activity and number of half-lives passed."],
            "faq": [
                {"q": "What is activity?", "a": "The number of decays per second, measured in becquerels (Bq). One Bq is one decay per second."},
                {"q": "Is half-life affected by temperature?", "a": "No. Nuclear decay is essentially independent of chemical or physical conditions."},
            ],
        },
    },
    {
        "slug": "radiation-dose-shielding-calculator", "engine": "radiation_dose", "category": "physics",
        "title": "Radiation Shielding & Dose Calculator",
        "h1": "Radiation Shielding Calculator",
        "description": "Exponential attenuation of radiation through a shield, with half-value and tenth-value layer thicknesses.",
        "keywords": "radiation shielding calculator, attenuation, half value layer, dose, gamma",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["I = I₀e^(−μx)", "Half- and tenth-value layers", "Attenuation curve"],
        "inputs": [
            {"id": "initial_dose", "label": "Initial intensity / dose rate", "type": "number", "default": 100, "unit": "", "min": 0, "max": 1e12, "step": 1, "slider": True},
            {"id": "mu", "label": "Attenuation coefficient", "type": "number", "default": 0.15, "unit": "cm⁻¹", "min": 0.000001, "max": 1000, "step": 0.01, "slider": True},
            {"id": "thickness", "label": "Shield thickness", "type": "number", "default": 5, "unit": "cm", "min": 0, "max": 1e6, "step": 0.5, "slider": True},
        ],
        "related": ["radioactivity-calculator", "modern-physics-calculator", "statics-pressure-calculator"],
        "content": {
            "how_it_works": ["A beam of gamma or X-rays loses intensity exponentially as it passes through matter because each layer absorbs a constant fraction. The half-value layer is the thickness that halves the intensity."],
            "formula": "I = I₀·e^(−μx)   |   HVL = ln2 / μ   |   TVL = ln10 / μ",
            "how_to": ["Enter the unshielded intensity or dose rate.", "Set the attenuation coefficient of the shielding material.", "Choose a thickness to see the transmitted intensity and the fraction blocked."],
            "faq": [
                {"q": "What is a half-value layer?", "a": "The thickness of material that reduces the radiation intensity to half. Ten such layers reduce it by a factor of about 1000."},
                {"q": "Why is lead used for shielding?", "a": "Lead has a high density and atomic number, giving a large attenuation coefficient for gamma rays, so thinner shields suffice."},
            ],
        },
    },
    {
        "slug": "astrophysics-calculator", "engine": "astrophysics", "category": "physics",
        "title": "Astrophysics Calculator (Orbits & Escape Velocity)",
        "h1": "Astrophysics Calculator",
        "description": "Surface gravity, orbital and escape velocities, orbital period and Schwarzschild radius for a massive body.",
        "keywords": "astrophysics calculator, orbital velocity, escape velocity, surface gravity, schwarzschild radius",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Surface gravity GM/R²", "Orbital & escape velocity", "Schwarzschild radius"],
        "inputs": [
            {"id": "mass", "label": "Mass of the body", "type": "number", "default": 1.989e30, "unit": "kg", "min": 1, "max": 1e45, "step": 1e25},
            {"id": "radius", "label": "Body radius", "type": "number", "default": 6.957e8, "unit": "m", "min": 1, "max": 1e15, "step": 1000, "slider": True},
            {"id": "orbit_radius", "label": "Orbit radius", "type": "number", "default": 1.496e11, "unit": "m", "min": 1, "max": 1e18, "step": 1e6},
        ],
        "related": ["gravitation-calculator", "projectile-orbit-simulator", "relativity-calculator"],
        "content": {
            "how_it_works": ["For a spherical body the surface gravity is GM/R² and the escape speed is √(2GM/R). A satellite at radius r orbits at √(GM/r). Compressing a mass within its Schwarzschild radius 2GM/c² turns it into a black hole."],
            "formula": "g = GM/R²   |   v_esc = √(2GM/R)   |   v_orb = √(GM/r)   |   R_s = 2GM/c²",
            "how_to": ["Enter the mass and radius of the body (Sun: 1.989×10³⁰ kg, 6.957×10⁸ m).", "Set the orbital radius for the satellite speed and period.", "Read the surface gravity, escape velocity and Schwarzschild radius."],
            "faq": [
                {"q": "What is the escape velocity from Earth?", "a": "About 11.2 km/s. From the Sun's surface it is about 618 km/s."},
                {"q": "What is the Schwarzschild radius?", "a": "The radius of the event horizon of a non-rotating black hole; for the Sun it is about 2.95 km."},
            ],
        },
    },
    {
        "slug": "measurement-errors-calculator", "engine": "measurement_errors", "category": "physics",
        "title": "Measurement & Error Propagation Calculator",
        "h1": "Measurement & Error Calculator",
        "description": "Percentage error of a measurement and propagation of uncertainties through sums or products.",
        "keywords": "error propagation calculator, percentage error, uncertainty, absolute error, relative error",
        "reviewed_on": "4 Dec 2026",
        "highlights": ["Percentage and absolute error", "Propagation for sums and products", "Error contribution chart"],
        "inputs": [
            {"id": "true_value", "label": "True / accepted value", "type": "number", "default": 9.81, "unit": "", "min": -1e12, "max": 1e12, "step": 0.01},
            {"id": "measured", "label": "Measured value", "type": "number", "default": 9.6, "unit": "", "min": -1e12, "max": 1e12, "step": 0.01},
            {"id": "operation", "label": "Propagation", "type": "radio", "default": "product", "options": ["product", "sum"]},
            {"id": "value_a", "label": "Quantity A", "type": "number", "default": 10, "unit": "", "min": -1e12, "max": 1e12, "step": 0.1},
            {"id": "err_a", "label": "Relative error in A", "type": "number", "default": 2, "unit": "%", "min": 0, "max": 100, "step": 0.1},
            {"id": "value_b", "label": "Quantity B", "type": "number", "default": 5, "unit": "", "min": -1e12, "max": 1e12, "step": 0.1},
            {"id": "err_b", "label": "Relative error in B", "type": "number", "default": 3, "unit": "%", "min": 0, "max": 100, "step": 0.1},
        ],
        "related": ["kinematics-calculator", "work-energy-power-calculator", "modern-physics-calculator"],
        "content": {
            "how_it_works": ["The percentage error compares a measurement with the accepted value. When quantities are combined, their relative uncertainties add in quadrature for products and quotients, while absolute uncertainties add in quadrature for sums and differences."],
            "formula": "% error = |measured − true|/true × 100   |   δ(AB)/AB = √((δA/A)² + (δB/B)²)",
            "how_to": ["Enter the true value and the measured value to get the percentage error.", "Choose whether the two quantities are multiplied/divided or added/subtracted.", "Enter each value and its percentage uncertainty to see the propagated result."],
            "faq": [
                {"q": "Why add uncertainties in quadrature?", "a": "Independent random errors partly cancel; combining them as the square root of the sum of squares is the standard statistical result."},
                {"q": "Difference between accuracy and precision?", "a": "Accuracy is closeness to the true value; precision is the reproducibility of repeated measurements."},
            ],
        },
    },
]
