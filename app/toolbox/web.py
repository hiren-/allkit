"""Web & network tools — IP/subnet maths, URLs and HTTP reference tables.

All work happens locally with the standard library; nothing is sent anywhere.
"""
import ipaddress
import re
import urllib.parse

from ..engine import format as f


# --------------------------------------------------------------------------- #
# schema / output helpers
# --------------------------------------------------------------------------- #
def _schema(slug, title, desc, keywords, inputs=None, highlights=None):
    return {
        "slug": slug, "engine": slug, "category": "web", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": highlights or [],
        "inputs": inputs or [], "related": [], "content": {},
    }


def _text_field(fid, label, default="", placeholder=""):
    return {"id": fid, "label": label, "type": "text", "default": default, "placeholder": placeholder}


def _number_field(fid, label, default=0, min_=None, max_=None, step="any"):
    d = {"id": fid, "label": label, "type": "number", "default": default, "step": step}
    if min_ is not None:
        d["min"] = min_
    if max_ is not None:
        d["max"] = max_
    return d


def _out(label, text, tables=None):
    vm = {"summary": f.summary(label, text, "", "INR", "text"),
          "output": {"label": label, "text": text}}
    if tables:
        vm["tables"] = tables
    return vm


def _kv_table(rows, title=None):
    return f.table(["Item", "Value"], rows, title)


def _err(label, message):
    return _out(label, message)


# --------------------------------------------------------------------------- #
# CIDR splitter
# --------------------------------------------------------------------------- #
def cidr_splitter(inputs, schema):
    value = (inputs.get("cidr") or "192.168.1.0/24").strip()
    new_prefix = int(f.numval(inputs.get("prefix"), 26))
    try:
        net = ipaddress.ip_network(value, strict=False)
    except ValueError as exc:
        return _err("CIDR splitter", "Invalid network '{}': {}".format(value, exc))

    max_prefix = net.max_prefixlen
    if not (net.prefixlen < new_prefix <= max_prefix):
        return _err(
            "CIDR splitter",
            "New prefix /{} must be larger than /{} and at most /{}.".format(
                new_prefix, net.prefixlen, max_prefix),
        )

    count = 2 ** (new_prefix - net.prefixlen)
    shown = min(count, 256)
    subnets = []
    for i, sub in enumerate(net.subnets(new_prefix=new_prefix)):
        if i >= shown:
            break
        subnets.append(str(sub))

    lines = list(subnets)
    if count > shown:
        lines.append("… and {} more".format(count - shown))
    text = "\n".join(lines)
    return _out(
        "{} subnets".format(f.int_(count)),
        text,
        {"subnets": f.table(["#", "Subnet"], [[str(i + 1), s] for i, s in enumerate(subnets)],
                            "{} × /{}".format(f.int_(count), new_prefix))},
    )


# --------------------------------------------------------------------------- #
# IP converter
# --------------------------------------------------------------------------- #
def ip_converter(inputs, schema):
    value = (inputs.get("ip") or "192.168.1.1").strip()
    try:
        addr = ipaddress.ip_address(value)
    except ValueError:
        try:
            addr = ipaddress.ip_address(int(value))
        except (ValueError, TypeError):
            return _err("IP converter", "Not a valid IP address or integer: '{}'".format(value))

    integer = int(addr)
    rows = [
        ["Version", "IPv{}".format(addr.version)],
        ["Compressed", addr.compressed],
        ["Expanded", addr.exploded],
        ["Integer (decimal)", str(integer)],
        ["Hex", "{:#x}".format(integer)],
        ["Reverse pointer", addr.reverse_pointer],
    ]
    text = "{} → {}".format(value, addr.compressed)
    return _out("Converted IP", text, {"conversion": _kv_table(rows, "Representations of {}".format(addr.compressed))})


# --------------------------------------------------------------------------- #
# IP range to CIDR
# --------------------------------------------------------------------------- #
def ip_range_to_cidr(inputs, schema):
    start = (inputs.get("start") or "192.168.1.0").strip()
    end = (inputs.get("end") or "192.168.1.255").strip()
    try:
        first = ipaddress.ip_address(start)
        last = ipaddress.ip_address(end)
        nets = list(ipaddress.summarize_address_range(first, last))
    except ValueError as exc:
        return _err("IP range to CIDR", "Invalid range: {}".format(exc))

    text = "\n".join(str(n) for n in nets)
    return _out(
        "{} CIDR block{}".format(f.int_(len(nets)), "" if len(nets) == 1 else "s"),
        text,
        {"cidrs": f.table(["#", "CIDR", "Network", "Broadcast"],
                          [[str(i + 1), str(n), str(n.network_address), str(n.broadcast_address)]
                           for i, n in enumerate(nets)], "{} – {}".format(start, end))},
    )


# --------------------------------------------------------------------------- #
# IPv6 calculator
# --------------------------------------------------------------------------- #
def ipv6_calculator(inputs, schema):
    value = (inputs.get("cidr") or "2001:db8::/32").strip()
    try:
        net = ipaddress.ip_network(value, strict=False)
    except ValueError as exc:
        return _err("IPv6 calculator", "Invalid IPv6 network '{}': {}".format(value, exc))
    if net.version != 6:
        return _err("IPv6 calculator", "'{}' is not an IPv6 network.".format(value))

    total = net.num_addresses
    first = net.network_address
    last = net.broadcast_address
    subnets64 = 2 ** max(0, 64 - net.prefixlen)
    rows = [
        ["Prefix length", "/{}".format(net.prefixlen)],
        ["Network", net.compressed],
        ["Expanded", net.exploded.split("/")[0]],
        ["First address", first.compressed],
        ["Last address", last.compressed],
        ["Total addresses", "{:,}".format(total)],
        ["/64 subnets", "{:,}".format(subnets64)],
        ["Reverse pointer", net.network_address.reverse_pointer],
    ]
    return _out(
        "IPv6 {}".format(net.compressed),
        "{} addresses in {}".format("{:,}".format(total), net.compressed),
        {"ipv6": _kv_table(rows, "IPv6 subnet details")},
    )


# --------------------------------------------------------------------------- #
# Subnet calculator (IPv4 / IPv6)
# --------------------------------------------------------------------------- #
def subnet_calculator(inputs, schema):
    ip = (inputs.get("ip") or "192.168.1.10").strip()
    prefix = int(f.numval(inputs.get("prefix"), 24))
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError as exc:
        return _err("Subnet calculator", "Invalid IP '{}': {}".format(ip, exc))

    max_prefix = addr.max_prefixlen
    if not (0 <= prefix <= max_prefix):
        return _err("Subnet calculator", "Prefix /{} is out of range for IPv{}.".format(prefix, addr.version))
    net = ipaddress.ip_network("{}/{}".format(ip, prefix), strict=False)

    network = net.network_address
    broadcast = net.broadcast_address
    total = net.num_addresses
    if addr.version == 4 and prefix <= 30:
        usable = total - 2
        first_usable = network + 1
        last_usable = broadcast - 1
    elif addr.version == 4:
        usable = total
        first_usable = network
        last_usable = broadcast
    else:
        usable = total
        first_usable = network
        last_usable = broadcast

    rows = [
        ["IP address", str(addr)],
        ["Network", "{}/{}".format(network, prefix)],
        ["Network address", str(network)],
        ["Broadcast address", str(broadcast)],
        ["Netmask", str(net.netmask)],
        ["Wildcard mask", str(net.hostmask)],
        ["First usable", str(first_usable)],
        ["Last usable", str(last_usable)],
        ["Total addresses", f.int_(total)],
        ["Usable hosts", f.int_(usable)],
        ["IP class / type", "Private" if addr.is_private else ("Loopback" if addr.is_loopback else "Public")],
    ]
    return _out(
        "{} · {} hosts".format("{}/{}".format(network, prefix), f.int_(usable)),
        "Network {}/{} · {} usable hosts".format(network, prefix, f.int_(usable)),
        {"subnet": _kv_table(rows, "Subnet details")},
    )


# --------------------------------------------------------------------------- #
# UTM builder / cleaner
# --------------------------------------------------------------------------- #
UTM_KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"]


def _append_query(url, params):
    parts = urllib.parse.urlsplit(url)
    existing = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    merged = existing + [(k, v) for k, v in params.items() if v != ""]
    query = urllib.parse.urlencode(merged, doseq=True)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def utm_builder(inputs, schema):
    url = (inputs.get("url") or "https://example.com/landing-page").strip()
    params = {k: (inputs.get(k) or "").strip() for k in UTM_KEYS}
    result = _append_query(url, params)
    rows = [[k.replace("utm_", "").title(), v or "—"] for k, v in params.items()]
    return _out(
        "Campaign URL",
        result,
        {"utm": f.table(["Parameter", "Value"], rows, "UTM parameters")},
    )


def utm_cleaner(inputs, schema):
    url = (inputs.get("url") or "").strip()
    if not url:
        return _err("Clean URL", "Paste a URL with tracking parameters to clean.")
    parts = urllib.parse.urlsplit(url)
    kept = []
    removed = []
    for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True):
        if key.lower().startswith("utm_"):
            removed.append(key)
        else:
            kept.append((key, value))
    query = urllib.parse.urlencode(kept, doseq=True)
    result = urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))
    text = result
    if removed:
        text += "\n\nRemoved: " + ", ".join(sorted(set(removed)))
    return _out(
        "{} parameter{} removed".format(len(removed), "" if len(removed) == 1 else "s"),
        text,
    )


# --------------------------------------------------------------------------- #
# HTTP headers reference (static — no network access)
# --------------------------------------------------------------------------- #
def http_headers_reference(inputs, schema):
    rows = [
        ["Accept", "Request", "Media types the client can handle", "application/json, text/html"],
        ["Accept-Encoding", "Request", "Compression the client supports", "gzip, br"],
        ["Authorization", "Request", "Credentials for the request", "Bearer <token>"],
        ["Cache-Control", "Both", "Caching directives", "no-cache, max-age=3600"],
        ["Content-Type", "Both", "Media type of the body", "application/json; charset=utf-8"],
        ["Content-Length", "Both", "Body size in bytes", "1024"],
        ["Cookie", "Request", "Stored cookies sent to the server", "session=abc123"],
        ["Set-Cookie", "Response", "Instructs the client to store a cookie", "id=1; HttpOnly; Secure"],
        ["ETag", "Response", "Opaque validator for a resource version", '"abc123"'],
        ["Host", "Request", "Target host and port", "example.com"],
        ["Location", "Response", "Redirect target", "https://example.com/new"],
        ["Origin", "Request", "Origin of a cross-site request", "https://app.example.com"],
        ["Referer", "Request", "Address of the linking page", "https://example.com/page"],
        ["User-Agent", "Request", "Client software identifier", "Mozilla/5.0 …"],
        ["Vary", "Response", "Headers that affect caching", "Accept-Encoding"],
    ]
    table = f.table(["Header", "Direction", "Purpose", "Example"], rows, "Common HTTP headers")
    text = "\n".join("{} — {} ({})".format(r[0], r[2], r[1]) for r in rows)
    return _out("{} headers".format(len(rows)), text, {"headers": table})


def request_headers_checker(inputs, schema):
    rows = [
        ["Strict-Transport-Security", "Enforces HTTPS", "max-age=63072000; includeSubDomains"],
        ["Content-Security-Policy", "Restricts resource origins", "default-src 'self'"],
        ["X-Content-Type-Options", "Stops MIME sniffing", "nosniff"],
        ["X-Frame-Options", "Blocks framing / clickjacking", "DENY"],
        ["Referrer-Policy", "Limits referrer leakage", "strict-origin-when-cross-origin"],
        ["Permissions-Policy", "Disables browser features", "geolocation=(), camera=()"],
        ["Cross-Origin-Opener-Policy", "Isolates browsing context", "same-origin"],
        ["Cross-Origin-Resource-Policy", "Restricts cross-origin reads", "same-origin"],
        ["Cache-Control", "Prevents sensitive caching", "no-store"],
    ]
    table = f.table(["Header", "What it does", "Recommended value"], rows, "Security header checklist")
    text = "\n".join("{}: {}".format(r[0], r[2]) for r in rows)
    note = ("This is a static reference. No request is made and no header data is read "
            "from your browser.")
    return _out("{} headers to review".format(len(rows)), text + "\n\n" + note, {"checklist": table})


# --------------------------------------------------------------------------- #
# Browser info (static reference — no user data collected)
# --------------------------------------------------------------------------- #
def browser_info(inputs, schema):
    rows = [
        ["Chrome", "Blink", "Chrome/<major>.0.0.0"],
        ["Edge", "Blink", "Edg/<major>.0.0.0"],
        ["Firefox", "Gecko", "Firefox/<major>.0"],
        ["Safari", "WebKit", "Version/<major>.0 Safari/<build>"],
        ["Opera", "Blink", "OPR/<major>.0.0.0"],
        ["Brave", "Blink", "Brave/<major>.0.0.0"],
        ["Samsung Internet", "Blink", "SamsungBrowser/<major>.0"],
    ]
    table = f.table(["Browser", "Rendering engine", "Typical UA token"], rows, "Browser reference")
    text = ("Static browser reference. This tool does not read, store or transmit any "
            "information about your device, browser or network.")
    return _out("Browser reference", text, {"browsers": table})


# --------------------------------------------------------------------------- #
# registry
# --------------------------------------------------------------------------- #
TOOLS = [
    _schema("cidr-splitter", "CIDR Splitter",
            "Split a CIDR block into smaller subnets of a chosen prefix length.",
            "cidr splitter, subnet split, vlsm",
            [_text_field("cidr", "Network (CIDR)", "192.168.1.0/24", "192.168.1.0/24"),
             _number_field("prefix", "New prefix length", 26, 0, 128, "1")]),
    _schema("ip-converter", "IP Converter",
            "Convert an IP address between dotted, IPv6, integer and hexadecimal forms.",
            "ip converter, ipv4 to integer, ipv6",
            [_text_field("ip", "IP address or integer", "192.168.1.1", "192.168.1.1")]),
    _schema("ip-range-to-cidr", "IP Range to CIDR",
            "Summarise a start–end IP range as the smallest set of CIDR blocks.",
            "ip range to cidr, range summarise",
            [_text_field("start", "Start IP", "192.168.1.0", "192.168.1.0"),
             _text_field("end", "End IP", "192.168.1.255", "192.168.1.255")]),
    _schema("ipv6-calculator", "IPv6 Calculator",
            "Inspect an IPv6 subnet — prefix, range, address count and /64 breakdown.",
            "ipv6 calculator, ipv6 subnet",
            [_text_field("cidr", "IPv6 network", "2001:db8::/32", "2001:db8::/32")]),
    _schema("subnet-calculator", "Subnet Calculator",
            "Network address, broadcast, netmask and usable host range for an IP and prefix.",
            "subnet calculator, netmask, broadcast",
            [_text_field("ip", "IP address", "192.168.1.10", "192.168.1.10"),
             _number_field("prefix", "Prefix length", 24, 0, 128, "1")]),
    _schema("browser-info", "Browser Info",
            "A static reference of browsers and their user-agent tokens — no data collected.",
            "browser info, user agent reference"),
    _schema("utm-builder", "UTM Builder",
            "Build a campaign URL with utm_source, medium, campaign, term and content.",
            "utm builder, campaign url, tracking",
            [_text_field("url", "Landing page URL", "https://example.com/landing-page", "https://example.com/page"),
             _text_field("utm_source", "Source", "newsletter", "newsletter"),
             _text_field("utm_medium", "Medium", "email", "email"),
             _text_field("utm_campaign", "Campaign", "spring_sale", "spring_sale"),
             _text_field("utm_term", "Term", "", "keyword"),
             _text_field("utm_content", "Content", "", "banner-a")]),
    _schema("utm-cleaner", "UTM Cleaner",
            "Strip utm_* tracking parameters from a URL.",
            "utm cleaner, remove tracking, strip utm",
            [_text_field("url", "URL with tracking", "https://example.com/page?utm_source=news&utm_medium=email",
                         "https://example.com/page?utm_source=…")]),
    _schema("http-headers-reference", "HTTP Headers Reference",
            "A quick reference of common request and response HTTP headers.",
            "http headers reference, request response headers"),
    _schema("request-headers-checker", "Request Headers Checker",
            "A static checklist of security headers to review — no request is sent.",
            "security headers, http security checklist"),
]

TOOL_ENGINES = {
    "cidr-splitter": cidr_splitter,
    "ip-converter": ip_converter,
    "ip-range-to-cidr": ip_range_to_cidr,
    "ipv6-calculator": ipv6_calculator,
    "subnet-calculator": subnet_calculator,
    "browser-info": browser_info,
    "utm-builder": utm_builder,
    "utm-cleaner": utm_cleaner,
    "http-headers-reference": http_headers_reference,
    "request-headers-checker": request_headers_checker,
}
