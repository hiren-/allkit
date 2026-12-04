"""Category metadata: order, titles, copy and the module that implements each category."""

CATEGORIES = [
    {
        "key": "wealth",
        "title": "Wealth, FIRE & Retirement",
        "emoji": "📈",
        "module": "wealth",
        "blurb": "SIP, lumpsum, SWP, FIRE number, retirement buckets, NPS, emergency funds and insurance "
                 "cover — plan your money with year-wise tables and charts.",
    },
    {
        "key": "govt-schemes",
        "title": "Government Schemes",
        "emoji": "🏛️",
        "module": "govt_schemes",
        "blurb": "PPF, NPS, UPS, Atal Pension Yojana, EPF/VPF, gratuity and Sukanya Samriddhi calculations.",
    },
    {
        "key": "finance",
        "title": "Loans & Banking",
        "emoji": "🏦",
        "module": "finance",
        "blurb": "Home, car and personal loan EMIs, FD/RD, rent vs buy, prepayment and loan eligibility.",
    },
    {
        "key": "ca-tax",
        "title": "CA & Income Tax",
        "emoji": "🧾",
        "module": "tax",
        "blurb": "Income tax, HRA, advance tax, presumptive taxation, F&O turnover, GST, capital gains and HUF.",
    },
    {
        "key": "trading",
        "title": "Trading & Markets",
        "emoji": "📊",
        "module": "trading",
        "blurb": "Position sizing, brokerage, risk-reward, drawdown, averaging, F&O margin and option Greeks.",
    },
    {
        "key": "commerce",
        "title": "Commerce & Business",
        "emoji": "💼",
        "module": "business",
        "blurb": "CTC to in-hand, margin vs markup, break-even, e-commerce profit, depreciation and more.",
    },
    {
        "key": "health",
        "title": "Health & Fitness",
        "emoji": "❤️",
        "module": "health",
        "blurb": "BMI, body fat, TDEE, pregnancy dates, ideal weight, weight loss and daily protein/water goals.",
    },
    {
        "key": "education",
        "title": "Education & Exams",
        "emoji": "🎓",
        "module": "education",
        "blurb": "CGPA/GPA, marks percentage, weighted grades, attendance and exam rank/result helpers.",
    },
    {
        "key": "maths",
        "title": "Maths",
        "emoji": "➗",
        "module": "maths",
        "blurb": "Graphing, trigonometry, triangles, circles, derivatives/integrals and equation solvers.",
    },
    {
        "key": "physics",
        "title": "Physics",
        "emoji": "🔭",
        "module": "physics",
        "blurb": "Kinematics, forces, energy, gravitation, rotation, pressure and interactive simulations.",
    },
    {
        "key": "chemistry",
        "title": "Chemistry",
        "emoji": "⚗️",
        "module": "chemistry",
        "blurb": "Acids/bases, atomic structure, equilibrium, kinetics, thermodynamics, electrochemistry and moles.",
    },
    {
        "key": "engineering",
        "title": "Engineering",
        "emoji": "📐",
        "module": "engineering",
        "blurb": "Percentage, Ohm's law, subnetting, concrete, brick, steel, construction cost and tiles.",
    },
    {
        "key": "agriculture",
        "title": "Agriculture & Farming",
        "emoji": "🌾",
        "module": "agriculture",
        "blurb": "Fertiliser, seed rate, crop profit, drip irrigation, solar pumps, KCC interest, PMFBY and milk pricing.",
    },
    {
        "key": "utility",
        "title": "Everyday & Utility",
        "emoji": "🔧",
        "module": "utility",
        "blurb": "Age/date difference, electricity bills, rooftop solar, usage simulators, discounts and trip costs.",
    },
    {
        "key": "astrology",
        "title": "Astrology",
        "emoji": "✨",
        "module": "astrology",
        "blurb": "Kundli, kundli matching, nakshatra, dasha, doshas, Sade Sati and today's panchang.",
    },
    {
        "key": "converters",
        "title": "Converters",
        "emoji": "🔁",
        "module": "converters",
        "blurb": "Length, weight, area, volume, time, speed, data storage and energy unit converters.",
    },
]

CATEGORY_BY_KEY = {c["key"]: c for c in CATEGORIES}
CATEGORY_TITLE = {c["key"]: c["title"] for c in CATEGORIES}
MODULES = [c["module"] for c in CATEGORIES]

# Lucide icon name per category (used in the sidebar and cards)
CATEGORY_ICONS = {
    "wealth": "trending-up",
    "govt-schemes": "landmark",
    "finance": "banknote",
    "ca-tax": "receipt-indian-rupee",
    "trading": "candlestick-chart",
    "commerce": "briefcase",
    "health": "heart-pulse",
    "education": "graduation-cap",
    "maths": "sigma",
    "physics": "orbit",
    "chemistry": "flask-conical",
    "engineering": "ruler",
    "agriculture": "sprout",
    "utility": "wrench",
    "astrology": "sparkles",
    "converters": "repeat",
}
