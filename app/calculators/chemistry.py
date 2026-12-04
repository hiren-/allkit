"""Chemistry calculators: acids/bases, atomic structure, equilibrium, kinetics,
thermodynamics, electrochemistry, moles/stoichiometry, analytical & organic,
solutions, titration curves and states of matter.

Every engine returns a JSON-serialisable view model built with the helpers in
``app.engine.format``. Numeric results use the ``num``/``text`` display kinds,
never currency.
"""
import math

from ..engine import format as f

# --------------------------------------------------------------------------- #
# constants (SI / common chemistry values)
# --------------------------------------------------------------------------- #
R = 8.314                    # J / (mol . K)
R_LATM = 0.082057            # L . atm / (mol . K)
F = 96485.0                  # C / mol
NA = 6.02214076e23           # 1 / mol
KW = 1.0e-14                 # water ion product at 25 C

LN2 = math.log(2.0)

# --------------------------------------------------------------------------- #
# small display helpers
# --------------------------------------------------------------------------- #
def _sci(x, precision=3):
    """Scientific-notation string for very large/small quantities."""
    if x is None:
        return "—"
    try:
        return "{:.{p}e}".format(float(x), p=precision - 1)
    except (TypeError, ValueError):
        return "—"


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


# --------------------------------------------------------------------------- #
# periodic table (used by the atomic-structure calculator)
# --------------------------------------------------------------------------- #
SYMBOLS = [
    "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne",
    "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar", "K", "Ca",
    "Sc", "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn",
    "Ga", "Ge", "As", "Se", "Br", "Kr", "Rb", "Sr", "Y", "Zr",
    "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd", "In", "Sn",
    "Sb", "Te", "I", "Xe", "Cs", "Ba", "La", "Ce", "Pr", "Nd",
    "Pm", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb",
    "Lu", "Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg",
    "Tl", "Pb", "Bi", "Po", "At", "Rn", "Fr", "Ra", "Ac", "Th",
    "Pa", "U", "Np", "Pu", "Am", "Cm", "Bk", "Cf", "Es", "Fm",
    "Md", "No", "Lr", "Rf", "Db", "Sg", "Bh", "Hs", "Mt", "Ds",
    "Rg", "Cn", "Nh", "Fl", "Mc", "Lv", "Ts", "Og",
]

NAMES = [
    "Hydrogen", "Helium", "Lithium", "Beryllium", "Boron", "Carbon",
    "Nitrogen", "Oxygen", "Fluorine", "Neon", "Sodium", "Magnesium",
    "Aluminium", "Silicon", "Phosphorus", "Sulfur", "Chlorine", "Argon",
    "Potassium", "Calcium", "Scandium", "Titanium", "Vanadium", "Chromium",
    "Manganese", "Iron", "Cobalt", "Nickel", "Copper", "Zinc", "Gallium",
    "Germanium", "Arsenic", "Selenium", "Bromine", "Krypton", "Rubidium",
    "Strontium", "Yttrium", "Zirconium", "Niobium", "Molybdenum",
    "Technetium", "Ruthenium", "Rhodium", "Palladium", "Silver", "Cadmium",
    "Indium", "Tin", "Antimony", "Tellurium", "Iodine", "Xenon", "Caesium",
    "Barium", "Lanthanum", "Cerium", "Praseodymium", "Neodymium",
    "Promethium", "Samarium", "Europium", "Gadolinium", "Terbium",
    "Dysprosium", "Holmium", "Erbium", "Thulium", "Ytterbium", "Lutetium",
    "Hafnium", "Tantalum", "Tungsten", "Rhenium", "Osmium", "Iridium",
    "Platinum", "Gold", "Mercury", "Thallium", "Lead", "Bismuth",
    "Polonium", "Astatine", "Radon", "Francium", "Radium", "Actinium",
    "Thorium", "Protactinium", "Uranium", "Neptunium", "Plutonium",
    "Americium", "Curium", "Berkelium", "Californium", "Einsteinium",
    "Fermium", "Mendelevium", "Nobelium", "Lawrencium", "Rutherfordium",
    "Dubnium", "Seaborgium", "Bohrium", "Hassium", "Meitnerium",
    "Darmstadtium", "Roentgenium", "Copernicium", "Nihonium", "Flerovium",
    "Moscovium", "Livermorium", "Tennessine", "Oganesson",
]

# aufbau (Madelung) filling order
_ORBITALS = [
    (1, "s"), (2, "s"), (2, "p"), (3, "s"), (3, "p"), (4, "s"), (3, "d"),
    (4, "p"), (5, "s"), (4, "d"), (5, "p"), (6, "s"), (4, "f"), (5, "d"),
    (6, "p"), (7, "s"), (5, "f"), (6, "d"), (7, "p"),
]
_LNUM = {"s": 0, "p": 1, "d": 2, "f": 3}


def _electron_config(z):
    """Return ``{(n, l): count}`` for atomic number ``z`` using aufbau order."""
    cfg = {}
    remaining = int(round(z))
    for n, l in _ORBITALS:
        if remaining <= 0:
            break
        capacity = 2 * (2 * _LNUM[l] + 1)
        take = min(capacity, remaining)
        cfg[(n, l)] = cfg.get((n, l), 0) + take
        remaining -= take
    return cfg


def _config_string(cfg):
    parts = []
    for n, l in _ORBITALS:
        c = cfg.get((n, l), 0)
        if c:
            parts.append("{}{}{}".format(n, l, c))
    return " ".join(parts)


def _zeff(z, cfg, target):
    """Effective nuclear charge for an electron in ``target`` orbital (Slater's rules)."""
    n0, l0 = target
    total = sum(cfg.values())
    if l0 in ("s", "p"):
        same = sum(c for (n, l), c in cfg.items() if n == n0 and l in ("s", "p")) - 1
        same = max(same, 0)
        same_factor = 0.30 if n0 == 1 else 0.35
        b = sum(c for (n, l), c in cfg.items() if n == (n0 - 1) and l in ("s", "p"))
        c = sum(c for (n, l), c in cfg.items() if n <= n0 - 2)
        c += sum(c for (n, l), c in cfg.items() if n == (n0 - 1) and l in ("d", "f"))
        shield = same * same_factor + 0.85 * b + 1.00 * c
    else:
        here = cfg.get((n0, l0), 0)
        shield = 0.35 * max(here - 1, 0) + 1.00 * (total - here)
    return z - shield


# =========================================================================== #
# 1. Acids, bases & buffers
# =========================================================================== #
def acids_bases(inputs, schema):
    mode = inputs.get("calc", "ph_from_h")
    h_in = f.numval(inputs.get("h_conc"), 0.01)
    ph_in = f.numval(inputs.get("ph"), 3.0)
    conc = f.numval(inputs.get("concentration"), 0.1)
    n_prot = max(f.numval(inputs.get("n_protons"), 1), 1)
    ka = f.numval(inputs.get("ka"), 1.8e-5)
    pka = f.numval(inputs.get("pka"), 4.74)
    base_c = f.numval(inputs.get("base_conc"), 0.1)
    acid_c = f.numval(inputs.get("acid_conc"), 0.1)

    h = h_in
    ph = None
    if mode == "h_from_ph":
        h = 10.0 ** (-ph_in)
    elif mode == "strong_acid":
        h = conc * n_prot
    elif mode == "strong_base":
        oh = conc * n_prot
        h = KW / oh if oh > 0 else 0.0
    elif mode == "weak_acid":
        c = max(conc, 0.0)
        if ka > 0:
            x = (-ka + math.sqrt(ka * ka + 4.0 * ka * c)) / 2.0
            h = x
            pka = -math.log10(ka)
        else:
            h = 0.0
    elif mode == "buffer":
        ph = pka + math.log10(base_c / acid_c) if acid_c > 0 and base_c > 0 else pka
        h = 10.0 ** (-ph)

    if ph is None:
        ph = -math.log10(h) if h and h > 0 else None
    poh = (14.0 - ph) if ph is not None else None
    oh = (KW / h) if h and h > 0 else None

    mode_titles = {
        "ph_from_h": "pH from hydrogen-ion concentration",
        "h_from_ph": "[H+] from pH",
        "strong_acid": "pH of a strong acid",
        "strong_base": "pH of a strong base",
        "weak_acid": "pH of a weak acid",
        "buffer": "Buffer pH (Henderson–Hasselbalch)",
    }
    cards = [
        f.card("pH", ph, mode_titles.get(mode, ""), kind="num"),
        f.card("pOH", poh, "14 − pH at 25 °C", kind="num"),
        f.card("[H⁺]", _sci(h), "mol/L", kind="text"),
        f.card("[OH⁻]", _sci(oh), "mol/L", kind="text"),
    ]
    stats = [
        f.stat("Solution", "Acidic" if (ph is not None and ph < 7) else ("Neutral" if ph == 7 else "Basic")),
        f.stat("pKw", "14.00", "at 25 °C"),
    ]
    if mode in ("weak_acid", "buffer"):
        stats.append(f.stat("pKa", f.num(pka, 2)))
        if acid_c > 0 and base_c > 0:
            stats.append(f.stat("[A⁻] / [HA]", f.ratio(base_c / acid_c, 2)))
    return {
        "summary": f.summary("pH", ph, mode_titles.get(mode, ""), kind="num"),
        "cards": cards,
        "stats": stats,
    }


# =========================================================================== #
# 2. Atomic structure
# =========================================================================== #
def atomic_structure(inputs, schema):
    z = int(round(f.numval(inputs.get("protons"), 11)))
    z = max(1, min(z, 118))
    neutrons = max(int(round(f.numval(inputs.get("neutrons"), 12))), 0)
    electrons = max(int(round(f.numval(inputs.get("electrons"), z))), 0)
    n_level = max(int(round(f.numval(inputs.get("energy_level"), 3))), 1)
    ion_charge = int(round(f.numval(inputs.get("charge"), 0)))

    symbol = SYMBOLS[z - 1]
    name = NAMES[z - 1]
    mass_number = z + neutrons
    isotope_mass = z * 1.00728 + neutrons * 1.00866 + electrons * 0.00054858

    cfg = _electron_config(z)
    filled = [(n, l) for n, l in _ORBITALS if cfg.get((n, l))]
    target = filled[-1] if filled else (1, "s")
    zeff = _zeff(z, cfg, target)

    # Bohr energy level (hydrogen-like with screened charge): E = -13.6 Zeff^2 / n^2 eV
    e_level = -13.6 * (zeff ** 2) / (n_level ** 2)

    ion_label = "neutral"
    if ion_charge > 0:
        ion_label = "{}⁺ cation".format(ion_charge)
    elif ion_charge < 0:
        ion_label = "{}⁻ anion".format(abs(ion_charge))

    rows = []
    for n, l in _ORBITALS:
        c = cfg.get((n, l), 0)
        if c:
            rows.append(["{}{}".format(n, l), str(c)])

    return {
        "summary": f.summary(
            "{} ({})".format(name, symbol),
            "Z = {}".format(z),
            "Mass number A = {} · {}".format(mass_number, ion_label),
            kind="text",
        ),
        "cards": [
            f.card("Protons (Z)", z, "atomic number", kind="int"),
            f.card("Neutrons (N)", neutrons, "in this isotope", kind="int"),
            f.card("Electrons", electrons, ion_label, kind="int"),
            f.card("Mass number (A)", mass_number, "Z + N", kind="int"),
        ],
        "stats": [
            f.stat("Effective nuclear charge (Zeff)", f.num(zeff, 2), "Slater's rules for {}".format(target[0]) + target[1]),
            f.stat("Isotope mass (sum of particles)", "{} u".format(f.num(isotope_mass, 3))),
            f.stat("Bohr energy, n = {}".format(n_level), "{} eV".format(f.num(e_level, 3))),
            f.stat("Electron configuration", _config_string(cfg)),
        ],
        "tables": {"orbitals": f.table(["Orbital", "Electrons"], rows, "Electron configuration")},
        "exportTables": ["orbitals"],
    }


# =========================================================================== #
# 3. Chemical equilibrium
# =========================================================================== #
def equilibrium(inputs, schema):
    kc = f.numval(inputs.get("kc"), 1.0e-5)
    temp = f.numval(inputs.get("temperature"), 298.15)
    delta_n = f.numval(inputs.get("delta_n"), -1.0)
    delta_h = f.numval(inputs.get("delta_h"), -92.0)   # kJ/mol
    t2 = f.numval(inputs.get("t2"), 350.0)

    kp = kc * ((R_LATM * temp) ** delta_n) if kc > 0 and temp > 0 else 0.0
    dg = -R * temp * math.log(kc) / 1000.0 if kc > 0 and temp > 0 else 0.0

    k2 = None
    if kc > 0 and temp > 0 and t2 > 0:
        exponent = math.log(kc) - (delta_h * 1000.0 / R) * (1.0 / t2 - 1.0 / temp)
        k2 = math.exp(exponent) if exponent < 700 else float("inf")

    direction = "Products favoured (K > 1)" if kc > 1 else "Reactants favoured (K < 1)"
    spont = "Spontaneous (ΔG° < 0)" if dg < 0 else "Non-spontaneous (ΔG° > 0)"

    return {
        "summary": f.summary("Equilibrium constant Kc", _sci(kc), direction, kind="text"),
        "cards": [
            f.card("Kp", _sci(kp), "Kp = Kc (RT)^Δn", kind="text"),
            f.card("ΔG°", "{} kJ/mol".format(f.num(dg, 2)), spont, kind="text"),
            f.card("K at {} K".format(f.num(t2, 0)), "{}".format(_sci(k2) if k2 is not None else "—"),
                   "van 't Hoff", kind="text"),
        ],
        "stats": [
            f.stat("Temperature", "{} K".format(f.num(temp, 2))),
            f.stat("Δn (moles gas)", f.num(delta_n, 0)),
            f.stat("ΔH°", "{} kJ/mol".format(f.num(delta_h, 2))),
            f.stat("Position of equilibrium", direction),
        ],
    }


# =========================================================================== #
# 4. Chemical kinetics
# =========================================================================== #
def kinetics(inputs, schema):
    order = int(round(f.numval(inputs.get("order"), 1)))
    order = min(max(order, 0), 2)
    k = f.numval(inputs.get("k"), 0.05)
    a0 = max(f.numval(inputs.get("a0"), 1.0), 1e-9)
    t = max(f.numval(inputs.get("time"), 60.0), 0.0)
    a_factor = f.numval(inputs.get("frequency_factor"), 1.0e13)
    ea = f.numval(inputs.get("activation_energy"), 100.0)  # kJ/mol
    temp = f.numval(inputs.get("temperature"), 300.0)

    def conc_at(tt):
        if order == 0:
            return max(a0 - k * tt, 0.0)
        if order == 1:
            return a0 * math.exp(-k * tt)
        return a0 / (1.0 + k * a0 * tt)

    if order == 0:
        half = a0 / (2.0 * k) if k > 0 else None
        order_label = "Zeroth order"
    elif order == 1:
        half = LN2 / k if k > 0 else None
        order_label = "First order"
    else:
        half = 1.0 / (k * a0) if k > 0 else None
        order_label = "Second order"

    k_arr = a_factor * math.exp(-ea * 1000.0 / (R * temp)) if temp > 0 else 0.0
    rate = k * (a0 ** order)
    conc_now = conc_at(t)

    steps = 30
    labels = []
    data = []
    for i in range(steps + 1):
        tt = t * i / float(steps)
        labels.append(f.num(tt, 1))
        data.append(round(conc_at(tt), 4))

    return {
        "summary": f.summary("Half-life", "{} s".format(f.num(half, 3)) if half is not None else "—",
                             order_label + " reaction", kind="text"),
        "cards": [
            f.card("Rate constant k", f.num(k, 4), "given", kind="num"),
            f.card("Initial rate", f.num(rate, 4), "k [A]^n", kind="num"),
            f.card("[A] at t = {} s".format(f.num(t, 0)), f.num(conc_now, 4), "mol/L", kind="num"),
            f.card("Arrhenius k", _sci(k_arr), "at {} K".format(f.num(temp, 0)), kind="text"),
        ],
        "stats": [
            f.stat("Reaction order", order_label),
            f.stat("Frequency factor A", _sci(a_factor)),
            f.stat("Activation energy Ea", "{} kJ/mol".format(f.num(ea, 1))),
        ],
        "chart": f.chart(
            "line",
            labels,
            [{"label": "[A] (mol/L)", "data": data, "fill": True}],
            False,
            "Concentration vs time",
            "Time (s)",
            "[A] (mol/L)",
        ),
    }


# =========================================================================== #
# 5. Chemical thermodynamics
# =========================================================================== #
def thermodynamics(inputs, schema):
    delta_h = f.numval(inputs.get("delta_h"), -285.8)      # kJ/mol
    delta_s = f.numval(inputs.get("delta_s"), -163.3)      # J/(mol·K)
    temp = f.numval(inputs.get("temperature"), 298.15)
    mass = f.numval(inputs.get("mass"), 100.0)             # g
    c_spec = f.numval(inputs.get("specific_heat"), 4.184)  # J/(g·°C)
    delta_t = f.numval(inputs.get("delta_t"), 25.0)        # °C

    dg = delta_h - temp * delta_s / 1000.0 if temp > 0 else delta_h

    k_eq = None
    if temp > 0:
        exponent = -dg * 1000.0 / (R * temp)
        if exponent > 700:
            k_eq = float("inf")
        else:
            k_eq = math.exp(exponent)

    q = mass * c_spec * delta_t  # J (heat for the calorimetry run)

    spont = "Spontaneous (ΔG < 0)" if dg < 0 else "Non-spontaneous (ΔG > 0)"
    if abs(dg) < 1e-6:
        spont = "At equilibrium (ΔG ≈ 0)"

    return {
        "summary": f.summary("Gibbs free energy ΔG", "{} kJ/mol".format(f.num(dg, 2)),
                             spont, kind="text"),
        "cards": [
            f.card("Enthalpy ΔH", "{} kJ/mol".format(f.num(delta_h, 2)), "given", kind="text"),
            f.card("Entropy ΔS", "{} J/(mol·K)".format(f.num(delta_s, 2)), "given", kind="text"),
            f.card("Equilibrium constant K", _sci(k_eq) if k_eq is not None else "—",
                   "K = e^(−ΔG/RT)", kind="text"),
            f.card("Calorimetry heat q", "{} J".format(f.num(q, 1)), "q = m c ΔT", kind="text"),
        ],
        "stats": [
            f.stat("Temperature", "{} K".format(f.num(temp, 2))),
            f.stat("ΔG = ΔH − TΔS", "{} kJ/mol".format(f.num(dg, 2))),
            f.stat("Spontaneity", spont),
        ],
    }


# =========================================================================== #
# 6. Electrochemistry
# =========================================================================== #
def electrochemistry(inputs, schema):
    e0 = f.numval(inputs.get("e0_cell"), 1.10)          # V
    n = f.numval(inputs.get("electrons"), 2.0)
    n = n if n > 0 else 1.0
    temp = f.numval(inputs.get("temperature"), 298.15)
    q = f.numval(inputs.get("quotient"), 0.01)
    current = f.numval(inputs.get("current"), 2.0)       # A
    time = f.numval(inputs.get("time"), 3600.0)          # s
    molar_mass = f.numval(inputs.get("molar_mass"), 63.55)

    if q > 0:
        e_cell = e0 - (R * temp / (n * F)) * math.log(q)
    else:
        e_cell = e0
    dg = -n * F * e_cell / 1000.0  # kJ/mol

    charge = current * time               # C
    moles_e = charge / F                  # mol electrons
    moles_metal = moles_e / n
    mass_dep = moles_metal * molar_mass

    return {
        "summary": f.summary("Cell potential (Nernst)", "{} V".format(f.num(e_cell, 4)),
                             "E = E° − (RT/nF) ln Q", kind="text"),
        "cards": [
            f.card("Standard E°cell", "{} V".format(f.num(e0, 3)), "given", kind="text"),
            f.card("ΔG", "{} kJ/mol".format(f.num(dg, 2)), "ΔG = −nFE", kind="text"),
            f.card("Charge passed", "{} C".format(f.num(charge, 1)), "Q = I t", kind="text"),
            f.card("Mass deposited", "{} g".format(f.num(mass_dep, 4)), "Faraday's law", kind="text"),
        ],
        "stats": [
            f.stat("Electrons transferred n", f.num(n, 0)),
            f.stat("Moles of electrons", _sci(moles_e)),
            f.stat("Moles of metal", _sci(moles_metal)),
            f.stat("Molar mass", "{} g/mol".format(f.num(molar_mass, 2))),
        ],
    }


# =========================================================================== #
# 7. Moles & stoichiometry
# =========================================================================== #
def moles_stoichiometry(inputs, schema):
    mass = f.numval(inputs.get("mass"), 50.0)                 # g
    molar_mass = f.numval(inputs.get("molar_mass"), 58.44)    # g/mol
    actual = f.numval(inputs.get("actual_mass"), 45.0)
    theoretical = f.numval(inputs.get("theoretical_mass"), 50.0)
    temp = f.numval(inputs.get("temperature"), 273.15)
    pressure = f.numval(inputs.get("pressure"), 1.0)
    compound = inputs.get("compound") or "the substance"

    moles = mass / molar_mass if molar_mass > 0 else 0.0
    particles = moles * NA
    gas_volume = moles * R_LATM * temp / pressure if pressure > 0 else 0.0
    yield_pct = actual / theoretical * 100.0 if theoretical > 0 else 0.0

    return {
        "summary": f.summary("Moles of {}".format(compound), f.num(moles, 4), "n = m / M", kind="num"),
        "cards": [
            f.card("Mass", "{} g".format(f.num(mass, 3)), "given", kind="text"),
            f.card("Molar mass", "{} g/mol".format(f.num(molar_mass, 3)), "given", kind="text"),
            f.card("Number of particles", _sci(particles), "N = n × Nᴀ", kind="text"),
            f.card("Gas volume", "{} L".format(f.num(gas_volume, 3)),
                   "at {} K, {} atm".format(f.num(temp, 1), f.num(pressure, 2)), kind="text"),
        ],
        "stats": [
            f.stat("Moles from mass", f.num(moles, 4)),
            f.stat("Percent yield", f.pct(yield_pct, 1), "actual / theoretical × 100"),
            f.stat("Actual mass", "{} g".format(f.num(actual, 3))),
            f.stat("Theoretical mass", "{} g".format(f.num(theoretical, 3))),
        ],
    }


# =========================================================================== #
# 8. Analytical & organic chemistry
# =========================================================================== #
def analytical_organic(inputs, schema):
    mode = inputs.get("mode", "beer")
    absorbance = f.numval(inputs.get("absorbance"), 0.75)
    epsilon = f.numval(inputs.get("epsilon"), 15000.0)       # L/(mol·cm)
    pathlength = f.numval(inputs.get("pathlength"), 1.0)     # cm
    concentration = f.numval(inputs.get("concentration"), 5.0e-5)  # mol/L
    d_solute = f.numval(inputs.get("distance_solute"), 3.2)
    d_solvent = f.numval(inputs.get("distance_solvent"), 8.0)
    carbons = f.numval(inputs.get("carbons"), 6)
    hydrogens = f.numval(inputs.get("hydrogens"), 6)
    nitrogens = f.numval(inputs.get("nitrogens"), 0)
    halogens = f.numval(inputs.get("halogens"), 0)

    a_calc = epsilon * pathlength * concentration
    c_calc = absorbance / (epsilon * pathlength) if epsilon > 0 and pathlength > 0 else 0.0
    rf = d_solute / d_solvent if d_solvent > 0 else 0.0
    dou = (2.0 * carbons + 2.0 + nitrogens - hydrogens - halogens) / 2.0

    titles = {
        "beer": "Beer–Lambert concentration",
        "rf": "Retention factor (Rf)",
        "dou": "Degree of unsaturation",
    }
    if mode == "beer":
        summary = f.summary("Absorbance A", f.num(a_calc, 3), titles[mode], kind="num")
    elif mode == "rf":
        summary = f.summary("Rf", f.num(rf, 3), titles[mode], kind="num")
    else:
        summary = f.summary("Degree of unsaturation", f.num(dou, 1),
                            "C{}H{}N{}X{}".format(int(carbons), int(hydrogens), int(nitrogens), int(halogens)),
                            kind="num")

    return {
        "summary": summary,
        "cards": [
            f.card("Absorbance A", f.num(a_calc, 3), "A = ε b c", kind="num"),
            f.card("Concentration (from A)", "{} mol/L".format(_sci(c_calc)), "c = A / (ε b)", kind="text"),
            f.card("Retention factor Rf", f.num(rf, 3), "distance solute / solvent", kind="num"),
            f.card("Degree of unsaturation", f.num(dou, 1), "(2C + 2 + N − H − X)/2", kind="num"),
        ],
        "stats": [
            f.stat("Molar absorptivity ε", "{} L/(mol·cm)".format(f.num(epsilon, 0))),
            f.stat("Path length b", "{} cm".format(f.num(pathlength, 2))),
            f.stat("Rf = {:.2f}".format(d_solute) + " / {:.2f}".format(d_solvent), f.num(rf, 3)),
        ],
    }


# =========================================================================== #
# 9. Solutions & concentration
# =========================================================================== #
def solutions_concentration(inputs, schema):
    mass = f.numval(inputs.get("mass_solute"), 5.844)            # g
    molar_mass = f.numval(inputs.get("molar_mass"), 58.44)      # g/mol
    volume = f.numval(inputs.get("volume"), 1.0)                # L
    solvent_mass = f.numval(inputs.get("solvent_mass"), 1.0)    # kg
    c1 = f.numval(inputs.get("c1"), 2.0)
    v1 = f.numval(inputs.get("v1"), 100.0)                      # mL
    v2 = f.numval(inputs.get("v2"), 500.0)                      # mL
    mass_solution = f.numval(inputs.get("mass_solution"), 1000.0)  # g
    solute_mg = f.numval(inputs.get("solute_mass_mg"), 5.0)     # mg

    moles = mass / molar_mass if molar_mass > 0 else 0.0
    molarity = moles / volume if volume > 0 else 0.0
    molality = moles / solvent_mass if solvent_mass > 0 else 0.0
    c2 = c1 * v1 / v2 if v2 > 0 else 0.0
    ppm = solute_mg / (mass_solution / 1000.0) if mass_solution > 0 else 0.0

    return {
        "summary": f.summary("Molarity", "{} mol/L".format(f.num(molarity, 4)),
                             "M = moles of solute / litres of solution", kind="text"),
        "cards": [
            f.card("Moles of solute", f.num(moles, 4), "n = m / M", kind="num"),
            f.card("Molarity (M)", f.num(molarity, 4), "mol/L", kind="num"),
            f.card("Molality (m)", f.num(molality, 4), "mol/kg solvent", kind="num"),
            f.card("Diluted concentration C2", f.num(c2, 4), "C1V1 = C2V2", kind="num"),
        ],
        "stats": [
            f.stat("Concentration C1", "{} mol/L".format(f.num(c1, 4))),
            f.stat("For V2 = {} mL".format(f.num(v2, 0)), "{} mol/L".format(f.num(c2, 4))),
            f.stat("Ppm (mass)", "{} ppm".format(f.num(ppm, 3))),
        ],
    }


# =========================================================================== #
# 10. Titration curve simulator
# =========================================================================== #
def titration_curve(inputs, schema):
    acid_type = inputs.get("acid_type", "strong")
    c_acid = f.numval(inputs.get("c_acid"), 0.1)
    v_acid = f.numval(inputs.get("v_acid"), 25.0)   # mL
    c_base = f.numval(inputs.get("c_base"), 0.1)
    ka = f.numval(inputs.get("ka"), 1.8e-5)
    show_markers = bool(inputs.get("show_equivalence", True))

    if c_base <= 0:
        c_base = 0.1
    n_acid = c_acid * v_acid / 1000.0
    veq = n_acid / c_base * 1000.0  # mL of base at equivalence
    pka = -math.log10(ka) if ka > 0 else 4.74

    def ph_at(vb):
        nb = c_base * vb / 1000.0
        vt = (v_acid + vb) / 1000.0
        if vt <= 0:
            return 7.0
        if acid_type == "strong":
            if nb < n_acid - 1e-12:
                h = (n_acid - nb) / vt
                return _clamp(-math.log10(h), 0.0, 14.0) if h > 0 else 7.0
            if abs(nb - n_acid) <= 1e-9:
                return 7.0
            oh = (nb - n_acid) / vt
            return _clamp(14.0 + math.log10(oh), 0.0, 14.0) if oh > 0 else 7.0
        # weak acid
        if nb <= 1e-12:
            c0 = n_acid / vt
            if ka > 0 and c0 > 0:
                x = (-ka + math.sqrt(ka * ka + 4.0 * ka * c0)) / 2.0
                return _clamp(-math.log10(x), 0.0, 14.0) if x > 0 else 7.0
            return 7.0
        if nb < n_acid * 0.999:
            return _clamp(pka + math.log10(nb / (n_acid - nb)), 0.0, 14.0)
        if nb <= n_acid * 1.001:
            c_a = n_acid / vt
            kb = KW / ka if ka > 0 else 0.0
            oh = math.sqrt(kb * c_a) if kb > 0 and c_a > 0 else 0.0
            return _clamp(14.0 + math.log10(oh), 0.0, 14.0) if oh > 0 else 7.0
        oh = (nb - n_acid) / vt
        return _clamp(14.0 + math.log10(oh), 0.0, 14.0) if oh > 0 else 7.0

    vmax = veq * 2.0 if veq > 0 else v_acid * 2.0
    if vmax <= 0:
        vmax = 50.0
    points = 120
    labels = []
    data = []
    table_rows = []
    for i in range(points + 1):
        vb = vmax * i / float(points)
        ph = ph_at(vb)
        labels.append(f.num(vb, 1))
        data.append(round(ph, 2))
        if i % 8 == 0 or i == points:
            table_rows.append([f.num(vb, 1), f.num(ph, 2)])

    ph_eq = 7.0
    if acid_type != "strong" and ka > 0:
        vt = (v_acid + veq) / 1000.0
        c_a = n_acid / vt if vt > 0 else 0.0
        kb = KW / ka
        oh = math.sqrt(kb * c_a) if c_a > 0 else 0.0
        ph_eq = _clamp(14.0 + math.log10(oh), 0.0, 14.0) if oh > 0 else 7.0

    ph_start = ph_at(0.0)

    note = None
    if show_markers:
        note = "Equivalence point at {} mL of base (pH ≈ {}).".format(f.num(veq, 2), f.num(ph_eq, 2))

    return {
        "summary": f.summary("pH at equivalence", f.num(ph_eq, 2),
                             "{} acid vs strong base · {} mL titrant".format(acid_type, f.num(veq, 2)),
                             kind="num"),
        "cards": [
            f.card("Initial pH", f.num(ph_start, 2), "before base added", kind="num"),
            f.card("Equivalence volume", "{} mL".format(f.num(veq, 2)), "moles base = moles acid", kind="text"),
            f.card("pH at equivalence", f.num(ph_eq, 2), "hydrolysis of salt", kind="num"),
            f.card("Half-equivalence pH", f.num(pka, 2), "= pKa (weak acid)", kind="num"),
        ],
        "stats": [
            f.stat("Acid", "{} M, {} mL".format(f.num(c_acid, 3), f.num(v_acid, 1))),
            f.stat("Base", "{} M".format(f.num(c_base, 3))),
            f.stat("Acid type", "Strong" if acid_type == "strong" else "Weak (Ka = {})".format(_sci(ka))),
        ],
        "chart": f.chart(
            "line",
            labels,
            [{"label": "pH", "data": data, "fill": False}],
            False,
            "Titration curve",
            "Volume of base added (mL)",
            "pH",
        ),
        "tables": {"points": f.table(["Volume base (mL)", "pH"], table_rows, "Titration data")},
        "exportTables": ["points"],
        "note": note,
    }


# =========================================================================== #
# 11. States of matter
# =========================================================================== #
def states_of_matter(inputs, schema):
    mode = inputs.get("mode", "ideal")
    pressure = f.numval(inputs.get("pressure"), 1.0)       # atm
    volume = f.numval(inputs.get("volume"), 22.414)        # L
    n = f.numval(inputs.get("moles"), 1.0)
    temp = f.numval(inputs.get("temperature"), 273.15)     # K
    a_vdw = f.numval(inputs.get("vdw_a"), 5.464)           # L²·atm/mol² (H₂O)
    b_vdw = f.numval(inputs.get("vdw_b"), 0.03049)         # L/mol
    melt = f.numval(inputs.get("melting_point"), 273.15)   # K
    boil = f.numval(inputs.get("boiling_point"), 373.15)   # K

    molar_volume = R_LATM * temp / pressure if pressure > 0 else 0.0
    p_ideal = n * R_LATM * temp / volume if volume > 0 else 0.0
    if volume - n * b_vdw > 0:
        p_vdw = n * R_LATM * temp / (volume - n * b_vdw) - a_vdw * (n ** 2) / (volume ** 2)
    else:
        p_vdw = float("nan")
    z_vdw = (p_vdw * volume / (n * R_LATM * temp)) if (n > 0 and temp > 0 and p_vdw == p_vdw) else float("nan")

    if temp < melt:
        phase = "Solid"
    elif temp < boil:
        phase = "Liquid"
    else:
        phase = "Gas"

    titles = {"ideal": "Ideal gas law", "vdw": "Van der Waals gas", "phase": "Phase behaviour"}

    return {
        "summary": f.summary(titles.get(mode, "Ideal gas law"),
                             "{} atm".format(f.num(p_vdw if mode == "vdw" else p_ideal, 3)),
                             "at {} K, {} L".format(f.num(temp, 2), f.num(volume, 2)),
                             kind="text"),
        "cards": [
            f.card("Ideal pressure", "{} atm".format(f.num(p_ideal, 4)), "P = nRT/V", kind="text"),
            f.card("Van der Waals pressure", "{} atm".format(f.num(p_vdw, 4)), "P = nRT/(V−nb) − an²/V²", kind="text"),
            f.card("Molar volume", "{} L/mol".format(f.num(molar_volume, 4)), "ideal gas", kind="text"),
            f.card("Compressibility Z", f.num(z_vdw, 4) if z_vdw == z_vdw else "—", "van der Waals", kind="num"),
        ],
        "stats": [
            f.stat("Moles n", f.num(n, 3)),
            f.stat("Phase at {} K".format(f.num(temp, 1)), phase),
            f.stat("Melting point", "{} K".format(f.num(melt, 1))),
            f.stat("Boiling point", "{} K".format(f.num(boil, 1))),
        ],
    }


# =========================================================================== #
# registry
# =========================================================================== #
ENGINES = {
    "acids-bases": acids_bases,
    "atomic-structure": atomic_structure,
    "equilibrium": equilibrium,
    "chemical-kinetics": kinetics,
    "chemical-thermodynamics": thermodynamics,
    "electrochemistry": electrochemistry,
    "moles-stoichiometry": moles_stoichiometry,
    "analytical-organic-chemistry": analytical_organic,
    "solutions-concentration": solutions_concentration,
    "titration-curve": titration_curve,
    "states-of-matter": states_of_matter,
}


SCHEMAS = [
    # ------------------------------------------------------------------ #
    {
        "slug": "acids-bases-calculator",
        "engine": "acids-bases",
        "category": "chemistry",
        "title": "Acids, Bases & pH Calculator",
        "h1": "Acids, Bases & pH Calculator",
        "description": "Find pH, pOH, [H⁺] and [OH⁻] for strong and weak acids, bases and buffer solutions using the Henderson–Hasselbalch equation.",
        "keywords": "ph calculator, poh, acid base, henderson hasselbalch, buffer, ka, weak acid",
        "highlights": [
            "pH and pOH for strong and weak acids/bases",
            "Henderson–Hasselbalch buffer pH",
            "[H⁺] and [OH⁻] in scientific notation",
        ],
        "inputs": [
            {"id": "calc", "label": "Calculation", "type": "select", "default": "ph_from_h", "options": [
                {"value": "ph_from_h", "label": "pH from [H⁺]"},
                {"value": "h_from_ph", "label": "[H⁺] from pH"},
                {"value": "strong_acid", "label": "Strong acid"},
                {"value": "strong_base", "label": "Strong base"},
                {"value": "weak_acid", "label": "Weak acid"},
                {"value": "buffer", "label": "Buffer (Henderson–Hasselbalch)"},
            ]},
            {"id": "h_conc", "label": "Hydrogen-ion concentration [H⁺]", "type": "number", "default": 0.01, "unit": "mol/L", "min": 1e-14, "max": 10, "step": 0.001},
            {"id": "ph", "label": "pH", "type": "number", "default": 3.0, "min": 0, "max": 14, "step": 0.1},
            {"id": "concentration", "label": "Concentration", "type": "number", "default": 0.1, "unit": "mol/L", "min": 0, "max": 10, "step": 0.01},
            {"id": "n_protons", "label": "Protons / hydroxides released", "type": "number", "default": 1, "min": 1, "max": 4, "step": 1},
            {"id": "ka", "label": "Acid dissociation constant Ka", "type": "number", "default": 1.8e-5, "min": 1e-14, "max": 1, "step": 1e-6},
            {"id": "pka", "label": "pKa", "type": "number", "default": 4.74, "min": -2, "max": 16, "step": 0.1},
            {"id": "base_conc", "label": "Buffer base [A⁻]", "type": "number", "default": 0.1, "unit": "mol/L", "min": 0, "max": 10, "step": 0.01},
            {"id": "acid_conc", "label": "Buffer acid [HA]", "type": "number", "default": 0.1, "unit": "mol/L", "min": 0, "max": 10, "step": 0.01},
        ],
        "related": ["titration-curve-simulator", "solutions-concentration-calculator", "chemical-equilibrium-calculator"],
        "content": {
            "how_it_works": [
                "pH is the negative base-10 logarithm of the hydrogen-ion concentration. For a strong acid all molecules dissociate, so [H⁺] equals the acid concentration times the number of ionisable protons.",
                "For a weak acid only a fraction dissociates; the equilibrium expression with Ka is solved as a quadratic. A buffer resists pH change and is described by the Henderson–Hasselbalch equation.",
            ],
            "formula": "pH = −log₁₀[H⁺]   ·   pH + pOH = 14 (25 °C)   ·   pH = pKa + log([A⁻]/[HA])",
            "how_to": [
                "Choose the calculation that matches your problem.",
                "Enter the concentration, Ka or pH shown in the question.",
                "Read pH, pOH and the ion concentrations from the result cards.",
            ],
            "faq": [
                {"q": "Why does pH + pOH equal 14?", "a": "At 25 °C water's ion product Kw = [H⁺][OH⁻] = 1×10⁻¹⁴, so pH + pOH = 14."},
                {"q": "What is a buffer?", "a": "A solution of a weak acid and its conjugate base that resists pH change; its pH is set by the pKa and the ratio of the two species."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "atomic-structure-calculator",
        "engine": "atomic-structure",
        "category": "chemistry",
        "title": "Atomic Structure Calculator",
        "h1": "Atomic Structure Calculator",
        "description": "Work out protons, neutrons, electrons, mass number, effective nuclear charge, isotope mass, Bohr energy level and the electron configuration of any element.",
        "keywords": "atomic structure calculator, protons neutrons electrons, effective nuclear charge, zeff, bohr energy, electron configuration, isotope mass",
        "highlights": [
            "Protons, neutrons, electrons and mass number",
            "Effective nuclear charge (Slater's rules)",
            "Bohr energy level and electron configuration",
        ],
        "inputs": [
            {"id": "protons", "label": "Protons (atomic number Z)", "type": "number", "default": 11, "min": 1, "max": 118, "step": 1, "slider": True},
            {"id": "neutrons", "label": "Neutrons", "type": "number", "default": 12, "min": 0, "max": 200, "step": 1},
            {"id": "electrons", "label": "Electrons", "type": "number", "default": 11, "min": 0, "max": 118, "step": 1},
            {"id": "energy_level", "label": "Bohr energy level n", "type": "number", "default": 3, "min": 1, "max": 7, "step": 1},
            {"id": "charge", "label": "Ion charge", "type": "number", "default": 0, "min": -4, "max": 4, "step": 1},
        ],
        "related": ["moles-stoichiometry-calculator", "chemical-kinetics-calculator", "states-of-matter-calculator"],
        "content": {
            "how_it_works": [
                "The atomic number Z is the number of protons and fixes the element. Neutrons set the isotope; their sum with protons is the mass number A.",
                "Effective nuclear charge Zeff is the net positive charge an electron feels after screening by other electrons, estimated here with Slater's rules. The Bohr model gives discrete energy levels E = −13.6 Zeff²/n² eV.",
            ],
            "formula": "A = Z + N   ·   Zeff = Z − S   ·   Eₙ = −13.6 Zeff² / n² eV",
            "how_to": [
                "Enter the number of protons (or use the slider to pick the element).",
                "Add the neutrons to define the isotope.",
                "Set the shell number n to see the corresponding Bohr energy.",
            ],
            "faq": [
                {"q": "What does Zeff mean?", "a": "Effective nuclear charge is the positive charge an electron experiences after the repulsion of other electrons is subtracted from the full nuclear charge."},
                {"q": "Is the Bohr model exact?", "a": "No — it is only exact for hydrogen-like (one-electron) systems, but it is a useful first estimate healthy for teaching."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "chemical-equilibrium-calculator",
        "engine": "equilibrium",
        "category": "chemistry",
        "title": "Chemical Equilibrium Calculator",
        "h1": "Chemical Equilibrium Calculator",
        "description": "Convert between Kc and Kp, find ΔG° from the equilibrium constant, and predict how K changes with temperature using the van 't Hoff equation.",
        "keywords": "equilibrium constant, kc, kp, gibbs free energy, van't hoff, delta g",
        "highlights": [
            "Kp from Kc using Kp = Kc(RT)^Δn",
            "ΔG° = −RT ln K",
            "Van 't Hoff temperature dependence",
        ],
        "inputs": [
            {"id": "kc", "label": "Equilibrium constant Kc", "type": "number", "default": 1e-5, "min": 1e-30, "max": 1e30, "step": 1e-5},
            {"id": "temperature", "label": "Temperature T₁", "type": "number", "default": 298.15, "unit": "K", "min": 1, "max": 5000, "step": 1},
            {"id": "delta_n", "label": "Δn (moles of gas)", "type": "number", "default": -1, "min": -10, "max": 10, "step": 1},
            {"id": "delta_h", "label": "Reaction enthalpy ΔH°", "type": "number", "default": -92.0, "unit": "kJ/mol", "min": -2000, "max": 2000, "step": 1},
            {"id": "t2", "label": "Temperature T₂", "type": "number", "default": 350, "unit": "K", "min": 1, "max": 5000, "step": 1},
        ],
        "related": ["chemical-thermodynamics-calculator", "acids-bases-calculator", "chemical-kinetics-calculator"],
        "content": {
            "how_it_works": [
                "The equilibrium constant relates the composition of a reaction at equilibrium to the standard free-energy change: ΔG° = −RT ln K.",
                "Kp and Kc differ only by the change in moles of gas, and the van 't Hoff equation gives how K shifts when the temperature changes.",
            ],
            "formula": "ΔG° = −RT ln K   ·   Kp = Kc(RT)^Δn   ·   ln(K₂/K₁) = −(ΔH/R)(1/T₂ − 1/T₁)",
            "how_to": [
                "Enter the equilibrium constant and the reaction temperature.",
                "Set Δn (products minus reactants in the gas phase) for the Kc→Kp conversion.",
                "Add ΔH to project the constant to a second temperature.",
            ],
            "faq": [
                {"q": "What does a large K mean?", "a": "K much greater than 1 means the products are strongly favoured at equilibrium; K much below 1 means reactants dominate."},
                {"q": "When can I use Kp = Kc(RT)^Δn?", "a": "When the gases behave ideally and concentrations are in mol/L with pressures in atm, using R = 0.0821 L·atm/mol·K."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "chemical-kinetics-calculator",
        "engine": "chemical-kinetics",
        "category": "chemistry",
        "title": "Chemical Kinetics Calculator",
        "h1": "Chemical Kinetics Calculator",
        "description": "Compute rate law, rate constant, half-life, concentration versus time and the Arrhenius temperature dependence for zero, first and second order reactions.",
        "keywords": "chemical kinetics calculator, rate law, half life, arrhenius, rate constant, reaction order",
        "highlights": [
            "Zero, first and second order reactions",
            "Half-life and concentration vs time chart",
            "Arrhenius k = A e^(−Ea/RT)",
        ],
        "inputs": [
            {"id": "order", "label": "Reaction order", "type": "select", "default": 1, "options": [
                {"value": 0, "label": "Zero order"},
                {"value": 1, "label": "First order"},
                {"value": 2, "label": "Second order"},
            ]},
            {"id": "k", "label": "Rate constant k", "type": "number", "default": 0.05, "min": 0, "max": 1000, "step": 0.001},
            {"id": "a0", "label": "Initial concentration [A]₀", "type": "number", "default": 1.0, "unit": "mol/L", "min": 1e-6, "max": 100, "step": 0.1},
            {"id": "time", "label": "Time to plot", "type": "number", "default": 60, "unit": "s", "min": 1, "max": 100000, "step": 1},
            {"id": "frequency_factor", "label": "Frequency factor A", "type": "number", "default": 1e13, "min": 1e-10, "max": 1e30, "step": 1e12},
            {"id": "activation_energy", "label": "Activation energy Ea", "type": "number", "default": 100, "unit": "kJ/mol", "min": 0, "max": 2000, "step": 1},
            {"id": "temperature", "label": "Temperature", "type": "number", "default": 300, "unit": "K", "min": 1, "max": 5000, "step": 1},
        ],
        "related": ["chemical-equilibrium-calculator", "chemical-thermodynamics-calculator", "atomic-structure-calculator"],
        "content": {
            "how_it_works": [
                "The rate law expresses how fast a reaction proceeds as a function of concentration: rate = k[A]ⁿ. The integrated form predicts concentration at any time, and the half-life depends on the order.",
                "The Arrhenius equation shows how the rate constant rises steeply with temperature for a given activation energy.",
            ],
            "formula": "rate = k[A]ⁿ   ·   t½ = ln2/k (first order)   ·   k = A e^(−Ea/RT)",
            "how_to": [
                "Pick the reaction order and enter the rate constant.",
                "Set the initial concentration and the time window to plot.",
                "Optionally enter A and Ea to get the Arrhenius rate at a temperature.",
            ],
            "faq": [
                {"q": "How does half-life depend on order?", "a": "For a first-order reaction the half-life is constant at ln2/k; for zero and second order it changes with concentration."},
                {"q": "What is activation energy?", "a": "The minimum energy molecules need to react; a small increase in Ea makes the rate far more temperature-sensitive."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "chemical-thermodynamics-calculator",
        "engine": "chemical-thermodynamics",
        "category": "chemistry",
        "title": "Chemical Thermodynamics Calculator",
        "h1": "Chemical Thermodynamics Calculator",
        "description": "Find Gibbs free energy from enthalpy and entropy, the equilibrium constant at a given temperature, and calorimetry heat q = mcΔT.",
        "keywords": "gibbs free energy, enthalpy, entropy, thermodynamics calculator, calorimetry, spontaneity",
        "highlights": [
            "ΔG = ΔH − TΔS with spontaneity",
            "Equilibrium constant K = e^(−ΔG/RT)",
            "Calorimetry q = m c ΔT",
        ],
        "inputs": [
            {"id": "delta_h", "label": "Enthalpy change ΔH", "type": "number", "default": -285.8, "unit": "kJ/mol", "min": -5000, "max": 5000, "step": 1},
            {"id": "delta_s", "label": "Entropy change ΔS", "type": "number", "default": -163.3, "unit": "J/(mol·K)", "min": -1000, "max": 1000, "step": 1},
            {"id": "temperature", "label": "Temperature", "type": "number", "default": 298.15, "unit": "K", "min": 1, "max": 5000, "step": 1},
            {"id": "mass", "label": "Calorimetry mass", "type": "number", "default": 100, "unit": "g", "min": 0, "max": 100000, "step": 1},
            {"id": "specific_heat", "label": "Specific heat capacity c", "type": "number", "default": 4.184, "unit": "J/(g·°C)", "min": 0, "max": 100, "step": 0.001},
            {"id": "delta_t", "label": "Temperature change ΔT", "type": "number", "default": 25, "unit": "°C", "min": -1000, "max": 1000, "step": 1},
        ],
        "related": ["chemical-equilibrium-calculator", "chemical-kinetics-calculator", "electrochemistry-calculator"],
        "content": {
            "how_it_works": [
                "Gibbs free energy combines enthalpy and entropy to tell whether a reaction is spontaneous at a given temperature: ΔG = ΔH − TΔS.",
                "ΔG is related to the equilibrium constant by ΔG = −RT ln K, and the heat exchanged in a calorimeter is q = mcΔT.",
            ],
            "formula": "ΔG = ΔH − TΔS   ·   K = e^(−ΔG/RT)   ·   q = m c ΔT",
            "how_to": [
                "Enter the reaction's enthalpy and entropy changes.",
                "Set the temperature to see ΔG and the equilibrium constant.",
                "Use the calorimetry fields for a heat-transfer experiment.",
            ],
            "faq": [
                {"q": "When is a reaction spontaneous?", "a": "When ΔG is negative. Exothermic reactions (ΔH < 0) with increasing entropy (ΔS > 0) are always spontaneous."},
                {"q": "Why does T matter?", "a": "The −TΔS term can flip the sign of ΔG, so a reaction that is non-spontaneous at low temperature can become spontaneous when heated."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "electrochemistry-calculator",
        "engine": "electrochemistry",
        "category": "chemistry",
        "title": "Electrochemistry Calculator (Nernst & Faraday)",
        "h1": "Electrochemistry Calculator",
        "description": "Apply the Nernst equation to find cell potential, relate it to ΔG, and use Faraday's laws to find charge and the mass deposited during electrolysis.",
        "keywords": "nernst equation, cell potential, electrochemistry calculator, faraday law, electrolysis, emf",
        "highlights": [
            "Nernst cell potential E = E° − (RT/nF) ln Q",
            "ΔG = −nFE",
            "Faraday's law: mass deposited from current",
        ],
        "inputs": [
            {"id": "e0_cell", "label": "Standard cell potential E°", "type": "number", "default": 1.10, "unit": "V", "min": -10, "max": 10, "step": 0.01},
            {"id": "electrons", "label": "Electrons transferred n", "type": "number", "default": 2, "min": 1, "max": 10, "step": 1},
            {"id": "temperature", "label": "Temperature", "type": "number", "default": 298.15, "unit": "K", "min": 1, "max": 5000, "step": 1},
            {"id": "quotient", "label": "Reaction quotient Q", "type": "number", "default": 0.01, "min": 1e-30, "max": 1e30, "step": 0.001},
            {"id": "current", "label": "Current I", "type": "number", "default": 2.0, "unit": "A", "min": 0, "max": 10000, "step": 0.1},
            {"id": "time", "label": "Time t", "type": "number", "default": 3600, "unit": "s", "min": 0, "max": 1000000, "step": 1},
            {"id": "molar_mass", "label": "Molar mass of metal", "type": "number", "default": 63.55, "unit": "g/mol", "min": 0.01, "max": 500, "step": 0.01},
        ],
        "related": ["chemical-thermodynamics-calculator", "moles-stoichiometry-calculator", "chemical-equilibrium-calculator"],
        "content": {
            "how_it_works": [
                "The Nernst equation corrects the standard cell potential for non-standard concentrations and pressures, using the reaction quotient Q.",
                "The electrical work done by the cell equals −nFE, linking electrochemistry to thermodynamics. Faraday's laws convert current and time into moles of electrons and mass of substance deposited.",
            ],
            "formula": "E = E° − (RT/nF) ln Q   ·   ΔG = −nFE   ·   m = (I t / nF) M",
            "how_to": [
                "Enter the standard cell potential and the number of electrons transferred.",
                "Set temperature and the reaction quotient for the Nernst correction.",
                "Add current, time and molar mass for the electrolysis mass.",
            ],
            "faq": [
                {"q": "What is F?", "a": "Faraday's constant, 96485 C/mol, is the charge on one mole of electrons."},
                {"q": "When is E equal to E°?", "a": "When Q = 1, i.e. all species are at standard concentrations (1 M) and gas pressures (1 atm)."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "moles-stoichiometry-calculator",
        "engine": "moles-stoichiometry",
        "category": "chemistry",
        "title": "Moles & Stoichiometry Calculator",
        "h1": "Moles & Stoichiometry Calculator",
        "description": "Convert between mass, moles and number of particles, find the ideal-gas volume and compute the percent yield of a reaction.",
        "keywords": "moles calculator, stoichiometry, molar mass, avogadro, gas volume, percent yield",
        "highlights": [
            "Mass ⇄ moles ⇄ particles",
            "Ideal-gas volume PV = nRT",
            "Percent yield from actual and theoretical mass",
        ],
        "inputs": [
            {"id": "compound", "label": "Compound name", "type": "text", "default": "Sodium chloride"},
            {"id": "mass", "label": "Mass of sample", "type": "number", "default": 50, "unit": "g", "min": 0, "max": 1000000, "step": 0.1},
            {"id": "molar_mass", "label": "Molar mass M", "type": "number", "default": 58.44, "unit": "g/mol", "min": 0.001, "max": 10000, "step": 0.01},
            {"id": "actual_mass", "label": "Actual yield", "type": "number", "default": 45, "unit": "g", "min": 0, "max": 1000000, "step": 0.1},
            {"id": "theoretical_mass", "label": "Theoretical yield", "type": "number", "default": 50, "unit": "g", "min": 0.001, "max": 1000000, "step": 0.1},
            {"id": "temperature", "label": "Gas temperature", "type": "number", "default": 273.15, "unit": "K", "min": 1, "max": 5000, "step": 1},
            {"id": "pressure", "label": "Gas pressure", "type": "number", "default": 1.0, "unit": "atm", "min": 0.001, "max": 1000, "step": 0.01},
        ],
        "related": ["solutions-concentration-calculator", "atomic-structure-calculator", "states-of-matter-calculator"],
        "content": {
            "how_it_works": [
                "The mole links mass to count: n = m / M. Multiplying by Avogadro's number gives the number of particles, and the ideal-gas law converts moles to volume.",
                "Percent yield compares the amount actually obtained with the theoretical maximum from the balanced equation.",
            ],
            "formula": "n = m / M   ·   N = n × Nᴀ   ·   PV = nRT   ·   % yield = (actual / theoretical) × 100",
            "how_to": [
                "Enter the sample mass and its molar mass to get moles.",
                "Read the particle count and, at the stated T and P, the gas volume.",
                "Enter actual and theoretical yields for the percentage yield.",
            ],
            "faq": [
                {"q": "What is Avogadro's number?", "a": "6.022 × 10²³, the number of particles in one mole of a substance."},
                {"q": "Why is yield below 100%?", "a": "Side reactions, incomplete reaction, transfer losses and impure reagents all reduce the isolated yield."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "analytical-organic-chemistry-calculator",
        "engine": "analytical-organic-chemistry",
        "category": "chemistry",
        "title": "Analytical & Organic Chemistry Calculator",
        "h1": "Analytical & Organic Chemistry Calculator",
        "description": "Use the Beer–Lambert law for absorbance and concentration, find the retention factor Rf from a TLC plate and calculate the degree of unsaturation of a formula.",
        "keywords": "beer lambert, absorbance, rf value, tlc, degree of unsaturation, organic chemistry calculator",
        "highlights": [
            "Beer–Lambert A = εbc",
            "TLC retention factor Rf",
            "Degree of unsaturation from a molecular formula",
        ],
        "inputs": [
            {"id": "mode", "label": "Calculation", "type": "select", "default": "beer", "options": [
                {"value": "beer", "label": "Beer–Lambert (absorbance)"},
                {"value": "rf", "label": "TLC retention factor Rf"},
                {"value": "dou", "label": "Degree of unsaturation"},
            ]},
            {"id": "absorbance", "label": "Measured absorbance A", "type": "number", "default": 0.75, "min": 0, "max": 10, "step": 0.01},
            {"id": "epsilon", "label": "Molar absorptivity ε", "type": "number", "default": 15000, "unit": "L/(mol·cm)", "min": 0, "max": 1000000, "step": 100},
            {"id": "pathlength", "label": "Path length b", "type": "number", "default": 1.0, "unit": "cm", "min": 0.001, "max": 100, "step": 0.1},
            {"id": "concentration", "label": "Concentration c", "type": "number", "default": 0.00005, "unit": "mol/L", "min": 0, "max": 1, "step": 1e-6},
            {"id": "distance_solute", "label": "Distance travelled by solute", "type": "number", "default": 3.2, "unit": "cm", "min": 0, "max": 100, "step": 0.1},
            {"id": "distance_solvent", "label": "Distance travelled by solvent", "type": "number", "default": 8.0, "unit": "cm", "min": 0.001, "max": 100, "step": 0.1},
            {"id": "carbons", "label": "Carbon atoms C", "type": "number", "default": 6, "min": 0, "max": 200, "step": 1},
            {"id": "hydrogens", "label": "Hydrogen atoms H", "type": "number", "default": 6, "min": 0, "max": 400, "step": 1},
            {"id": "nitrogens", "label": "Nitrogen atoms N", "type": "number", "default": 0, "min": 0, "max": 50, "step": 1},
            {"id": "halogens", "label": "Halogen atoms X", "type": "number", "default": 0, "min": 0, "max": 50, "step": 1},
        ],
        "related": ["solutions-concentration-calculator", "acids-bases-calculator", "moles-stoichiometry-calculator"],
        "content": {
            "how_it_works": [
                "The Beer–Lambert law relates how much light a solution absorbs to its concentration, the path length and the molar absorptivity.",
                "In thin-layer chromatography the retention factor Rf is the distance the spot moved divided by the distance the solvent front moved. The degree of unsaturation counts rings and π bonds in a molecular formula.",
            ],
            "formula": "A = ε b c   ·   Rf = distance(solute) / distance(solvent)   ·   DoU = (2C + 2 + N − H − X)/2",
            "how_to": [
                "For absorbance, enter ε, the path length and concentration (or back-calculate from a measured A).",
                "For TLC, measure both distances from the origin line.",
                "For a structure, enter the molecular formula's atom counts.",
            ],
            "faq": [
                {"q": "What is a good Rf value?", "a": "Around 0.2–0.4 is usually ideal for a TLC separation; values near 0 or 1 mean the compound barely or fully moves."},
                {"q": "What does DoU = 4 mean?", "a": "Four degrees of unsaturation, consistent with a benzene ring (three double bonds plus one ring)."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "solutions-concentration-calculator",
        "engine": "solutions-concentration",
        "category": "chemistry",
        "title": "Solutions & Concentration Calculator",
        "h1": "Solutions & Concentration Calculator",
        "description": "Find molarity, molality, dilution concentration and ppm for any solution from mass, molar mass, volume and solvent mass.",
        "keywords": "molarity calculator, molality, dilution calculator, c1v1 c2v2, ppm, concentration",
        "highlights": [
            "Molarity and molality",
            "Dilution C₁V₁ = C₂V₂",
            "Parts per million (ppm)",
        ],
        "inputs": [
            {"id": "mass_solute", "label": "Mass of solute", "type": "number", "default": 5.844, "unit": "g", "min": 0, "max": 1000000, "step": 0.001},
            {"id": "molar_mass", "label": "Molar mass of solute", "type": "number", "default": 58.44, "unit": "g/mol", "min": 0.001, "max": 10000, "step": 0.01},
            {"id": "volume", "label": "Volume of solution", "type": "number", "default": 1.0, "unit": "L", "min": 0, "max": 100000, "step": 0.001},
            {"id": "solvent_mass", "label": "Mass of solvent", "type": "number", "default": 1.0, "unit": "kg", "min": 0, "max": 100000, "step": 0.001},
            {"id": "c1", "label": "Stock concentration C₁", "type": "number", "default": 2.0, "unit": "mol/L", "min": 0, "max": 1000, "step": 0.01},
            {"id": "v1", "label": "Stock volume V₁", "type": "number", "default": 100, "unit": "mL", "min": 0, "max": 100000, "step": 1},
            {"id": "v2", "label": "Final volume V₂", "type": "number", "default": 500, "unit": "mL", "min": 0.001, "max": 100000, "step": 1},
            {"id": "mass_solution", "label": "Mass of solution (ppm)", "type": "number", "default": 1000, "unit": "g", "min": 0.001, "max": 1000000, "step": 1},
            {"id": "solute_mass_mg", "label": "Mass of solute (ppm)", "type": "number", "default": 5, "unit": "mg", "min": 0, "max": 1000000, "step": 0.1},
        ],
        "related": ["moles-stoichiometry-calculator", "acids-bases-calculator", "titration-curve-simulator"],
        "content": {
            "how_it_works": [
                "Molarity is moles of solute per litre of solution; molality uses kilograms of solvent instead, which makes it independent of temperature.",
                "Dilution conserves the number of moles, so C₁V₁ = C₂V₂. Very dilute concentrations are often expressed in parts per million.",
            ],
            "formula": "M = n / V   ·   m = n / kg solvent   ·   C₁V₁ = C₂V₂   ·   ppm = mg solute / kg solution",
            "how_to": [
                "Enter the solute mass and molar mass to get moles.",
                "Add the solution volume for molarity and the solvent mass for molality.",
                "Use the dilution and ppm sections for stock solutions and trace analysis.",
            ],
            "faq": [
                {"q": "Molarity or molality?", "a": "Molarity (mol/L) is convenient at fixed temperature; molality (mol/kg) is preferred when temperature changes because it does not depend on volume."},
                {"q": "What is 1 ppm?", "a": "One part per million by mass — 1 mg of solute per kilogram of solution, equivalent to 1 mg/L for dilute aqueous solutions."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "titration-curve-simulator",
        "engine": "titration-curve",
        "category": "chemistry",
        "title": "Titration Curve Simulator",
        "h1": "Titration Curve Simulator",
        "description": "Simulate the pH curve for a strong or weak acid titrated with a strong base, locate the equivalence point and see the buffer region.",
        "keywords": "titration curve, ph curve, equivalence point, strong acid weak acid, titration simulator",
        "highlights": [
            "Strong and weak acid titration curves",
            "Equivalence volume and pH",
            "Buffer region and half-equivalence pKa",
        ],
        "inputs": [
            {"id": "acid_type", "label": "Acid type", "type": "radio", "default": "strong", "options": [
                {"value": "strong", "label": "Strong acid (HCl)"},
                {"value": "weak", "label": "Weak acid (CH₃COOH)"},
            ]},
            {"id": "c_acid", "label": "Acid concentration", "type": "number", "default": 0.1, "unit": "mol/L", "min": 0.0001, "max": 10, "step": 0.01},
            {"id": "v_acid", "label": "Acid volume", "type": "number", "default": 25, "unit": "mL", "min": 0.1, "max": 1000, "step": 1},
            {"id": "c_base", "label": "Base concentration", "type": "number", "default": 0.1, "unit": "mol/L", "min": 0.0001, "max": 10, "step": 0.01},
            {"id": "ka", "label": "Acid dissociation constant Ka", "type": "number", "default": 1.8e-5, "min": 1e-14, "max": 1, "step": 1e-6},
            {"id": "show_equivalence", "label": "Show equivalence-point note", "type": "checkbox", "default": True},
        ],
        "related": ["acids-bases-calculator", "solutions-concentration-calculator", "chemical-equilibrium-calculator"],
        "content": {
            "how_it_works": [
                "The simulator adds small increments of strong base to an acid and computes the pH after each addition. Before the equivalence point the acid (or its buffer) controls the pH; after it, excess strong base dominates.",
                "For a weak acid the pH at half-equivalence equals the pKa, and the equivalence point is basic because the conjugate base hydrolyses.",
            ],
            "formula": "Strong acid: pH = −log([H⁺])   ·   Weak acid: pH = pKa + log([A⁻]/[HA])   ·   Equivalence: n(base) = n(acid)",
            "how_to": [
                "Choose strong or weak acid and enter its concentration and volume.",
                "Set the titrant (base) concentration.",
                "Read the curve, the equivalence volume and the pH at equivalence.",
            ],
            "faq": [
                {"q": "Why is the equivalence pH above 7 for a weak acid?", "a": "At equivalence the solution contains the conjugate base, which reacts with water to produce hydroxide ions."},
                {"q": "What is the half-equivalence point?", "a": "The point where half the acid has been neutralised; here pH = pKa, the most useful reading for identifying a weak acid."},
            ],
        },
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "states-of-matter-calculator",
        "engine": "states-of-matter",
        "category": "chemistry",
        "title": "States of Matter Calculator (Ideal & Van der Waals)",
        "h1": "States of Matter Calculator",
        "description": "Compare ideal-gas and van der Waals pressures, find molar volume and compressibility, and identify the phase of a substance at a given temperature.",
        "keywords": "ideal gas law, van der waals, states of matter, molar volume, compressibility, phase",
        "highlights": [
            "Ideal gas PV = nRT",
            "Van der Waals real-gas correction",
            "Phase identification from melting/boiling points",
        ],
        "inputs": [
            {"id": "mode", "label": "Model", "type": "select", "default": "ideal", "options": [
                {"value": "ideal", "label": "Ideal gas law"},
                {"value": "vdw", "label": "Van der Waals gas"},
                {"value": "phase", "label": "Phase behaviour"},
            ]},
            {"id": "pressure", "label": "Pressure P", "type": "number", "default": 1.0, "unit": "atm", "min": 0.001, "max": 10000, "step": 0.01},
            {"id": "volume", "label": "Volume V", "type": "number", "default": 22.414, "unit": "L", "min": 0.001, "max": 1000000, "step": 0.001},
            {"id": "moles", "label": "Moles n", "type": "number", "default": 1.0, "unit": "mol", "min": 0.0001, "max": 100000, "step": 0.01},
            {"id": "temperature", "label": "Temperature T", "type": "number", "default": 273.15, "unit": "K", "min": 0.1, "max": 100000, "step": 0.01},
            {"id": "vdw_a", "label": "Van der Waals constant a", "type": "number", "default": 5.464, "unit": "L²·atm/mol²", "min": 0, "max": 100, "step": 0.001},
            {"id": "vdw_b", "label": "Van der Waals constant b", "type": "number", "default": 0.03049, "unit": "L/mol", "min": 0, "max": 10, "step": 0.0001},
            {"id": "melting_point", "label": "Melting point", "type": "number", "default": 273.15, "unit": "K", "min": 0, "max": 100000, "step": 0.1},
            {"id": "boiling_point", "label": "Boiling point", "type": "number", "default": 373.15, "unit": "K", "min": 0, "max": 100000, "step": 0.1},
        ],
        "related": ["moles-stoichiometry-calculator", "chemical-kinetics-calculator", "chemical-thermodynamics-calculator"],
        "content": {
            "how_it_works": [
                "The ideal-gas law treats molecules as point particles with no interactions. The van der Waals equation adds a correction for molecular volume (b) and attractive forces (a), which improves accuracy at high pressure.",
                "Compressibility Z = PV/nRT is 1 for an ideal gas; deviations signal real-gas behaviour. The phase at a given temperature follows from the melting and boiling points.",
            ],
            "formula": "PV = nRT   ·   P = nRT/(V − nb) − a n²/V²   ·   Z = PV/nRT",
            "how_to": [
                "Choose ideal, van der Waals or phase behaviour.",
                "Enter P, V, n and T to compare the pressures from both gas models.",
                "Set melting and boiling points to identify the phase at temperature T.",
            ],
            "faq": [
                {"q": "When does the ideal-gas law fail?", "a": "At high pressure and low temperature, where molecular volume and attractions become significant."},
                {"q": "What is molar volume at STP?", "a": "About 22.4 L/mol at 273.15 K and 1 atm for an ideal gas."},
            ],
        },
    },
]
