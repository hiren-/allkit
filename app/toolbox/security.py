"""Security tools — passwords, secrets, hashes, TOTP and keys. All generation is local."""
import base64
import hashlib
import hmac
import json
import math
import re
import secrets
import string
import struct
import time

from ..engine import format as f


# --------------------------------------------------------------------------- #
# helpers / schemas
# --------------------------------------------------------------------------- #
def _schema(slug, title, desc, keywords, inputs=None):
    return {
        "slug": slug, "engine": slug, "category": "security", "title": title, "h1": title,
        "description": desc, "keywords": keywords, "highlights": [],
        "inputs": inputs if inputs is not None else [],
        "related": [], "content": {},
    }


def _out(label, text, summary=None):
    s = summary if summary is not None else (text if len(text) <= 80 else text[:77] + "…")
    return {"summary": f.summary(label, s, "", "INR", "text"),
            "output": {"label": label, "text": text}}


def _length(inputs, default=16, lo=1, hi=512):
    return int(f.clamp(f.numval(inputs.get("length"), default), lo, hi))


# --------------------------------------------------------------------------- #
# passwords / secrets
# --------------------------------------------------------------------------- #
_AMBIGUOUS = set("Il1O0o")


def password_generator(inputs, schema):
    length = _length(inputs, 16, 4, 128)
    exclude = bool(inputs.get("exclude_ambiguous"))
    sets = []
    if inputs.get("lowercase", True):
        sets.append(string.ascii_lowercase)
    if inputs.get("uppercase", True):
        sets.append(string.ascii_uppercase)
    if inputs.get("digits", True):
        sets.append(string.digits)
    if inputs.get("symbols", False):
        sets.append("!@#$%^&*()-_=+[]{};:,.?/")
    if not sets:
        sets = [string.ascii_letters + string.digits]
    if exclude:
        sets = ["".join(c for c in s if c not in _AMBIGUOUS) or s for s in sets]
    pool = "".join(sets)
    rng = secrets.SystemRandom()
    chars = [secrets.choice(s) for s in sets]
    chars += [secrets.choice(pool) for _ in range(max(0, length - len(chars)))]
    rng.shuffle(chars)
    pwd = "".join(chars[:length])
    entropy = length * math.log2(len(pool))
    text = ("{}\n\nLength   {} characters\nPool     {} characters\nEntropy  {:.1f} bits").format(
        pwd, length, len(pool), entropy)
    return _out("Password", text, summary="{} chars · {:.0f} bits".format(length, entropy))


_WORDS = (
    "able acid acorn actor adapt agent agile alarm album alert alien alley amber angel angle "
    "animal ankle apple apron arch arena argue armor arrow artist aspect atlas atom attic autumn "
    "bacon badge bagel baker balance ballad bamboo banana banner barrel basket batch beacon beam "
    "beaver bedrock beetle begin below bench berry bicycle bishop bison blanket blossom board "
    "bonus border bottle boulder bracket breeze bridge bright bronze brook bubble bucket buffalo "
    "bundle burrow butter cabin cable cactus camera candle canyon carbon cargo carpet castle "
    "cavern cedar cement census cherry chief circle citrus clever cliff cloud cobalt coffee comet "
    "compass copper coral cosmic cotton cougar council covert coyote cradle crane crater crystal "
    "cursor cyclist daisy dancer dawn decoy delta denim desert dessert detail diner dolphin dome "
    "donkey drift dune eagle early earth easel ember emerald engine ethics falcon family farmer "
    "feather fern fiddle figure filter finch flame flint flower forest fossil fountain fox frost "
    "galaxy garden garlic gecko gentle giant ginger glacier glider globe granite grape gravity "
    "grove guitar harbor harvest hawk hazel helmet heron hickory hollow honey horizon hound "
    "island ivory jacket jaguar jasmine jelly jungle juniper kernel kettle keystone kitten koala "
    "ladder lagoon lantern laser lattice lavender ledger lemon leopard lily linen lizard lobster "
    "locket lotus lumber lunar lyric magnet mango maple marble marin meadow melody mentor meteor "
    "midnight mineral mirror mission mitten molecule monsoon mosaic motion mountain nectar needle"
).split()


def passphrase_generator(inputs, schema):
    words = int(f.clamp(f.numval(inputs.get("words"), 4), 2, 12))
    sep = str(inputs.get("separator") or "-")
    if sep == "space":
        sep = " "
    capitalize = bool(inputs.get("capitalize"))
    add_number = bool(inputs.get("add_number"))
    chosen = [secrets.choice(_WORDS) for _ in range(words)]
    if capitalize:
        chosen = [w.capitalize() for w in chosen]
    phrase = sep.join(chosen)
    if add_number:
        phrase += sep + str(secrets.randbelow(90) + 10)
    entropy = words * math.log2(len(_WORDS))
    text = ("{}\n\nWords    {}\nEntropy  {:.1f} bits").format(phrase, words, entropy)
    return _out("Passphrase", text, summary="{} words · {:.0f} bits".format(words, entropy))


def pin_generator(inputs, schema):
    length = _length(inputs, 4, 3, 16)
    grouped = bool(inputs.get("grouped"))
    digits = "".join(str(secrets.randbelow(10)) for _ in range(length))
    display = " ".join(digits[i:i + 4] for i in range(0, len(digits), 4)) if grouped else digits
    entropy = length * math.log2(10)
    text = "{}\n\nLength   {} digits\nEntropy  {:.1f} bits".format(display, length, entropy)
    return _out("PIN", text, summary="{} digits".format(length))


def secret_generator(inputs, schema):
    nbytes = _length(inputs, 32, 8, 128)
    count = int(f.clamp(f.numval(inputs.get("count"), 1), 1, 20))
    fmt = str(inputs.get("format") or "urlsafe")
    tokens = []
    for _ in range(count):
        raw = secrets.token_bytes(nbytes)
        if fmt == "hex":
            tokens.append(raw.hex())
        elif fmt == "base64":
            tokens.append(base64.b64encode(raw).decode())
        else:
            tokens.append(secrets.token_urlsafe(nbytes))
    text = "\n".join(tokens)
    return _out("Secret{}".format("s" if count > 1 else ""), text,
                summary="{} token(s) · {} bytes".format(count, nbytes))


# --------------------------------------------------------------------------- #
# hashing
# --------------------------------------------------------------------------- #
def hash_generator(inputs, schema):
    text_in = str(inputs.get("text") if inputs.get("text") is not None else "")
    algo = str(inputs.get("algorithm") or "sha256").lower()
    if algo not in ("md5", "sha1", "sha256", "sha512"):
        algo = "sha256"
    digest = hashlib.new(algo, text_in.encode("utf-8")).hexdigest()
    out = ("{}\n\nInput      {}\nAlgorithm  {}\nBytes      {}".format(
        digest, repr(text_in) if len(text_in) <= 60 else repr(text_in[:57] + "…"),
        algo, len(digest) // 2))
    return _out("{} hash".format(algo.upper()), out, summary=digest[:24] + "…")


# --------------------------------------------------------------------------- #
# TOTP (RFC 6238)
# --------------------------------------------------------------------------- #
_DEFAULT_TOTP_SECRET = "JBSWY3DPEHPK3PXP"


def _b32_decode(secret):
    s = re.sub(r"[^A-Za-z2-7]", "", str(secret or "")).upper()
    if not s:
        s = _DEFAULT_TOTP_SECRET
    s += "=" * (-len(s) % 8)
    try:
        return base64.b32decode(s, casefold=True)
    except Exception:  # noqa: BLE001 - fall back to raw bytes so a bad secret never crashes
        return str(secret or _DEFAULT_TOTP_SECRET).encode("utf-8")


def _hotp(key, counter, digits, algo):
    digest = hmac.new(key, struct.pack(">Q", counter), getattr(hashlib, algo)).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(code % (10 ** digits)).zfill(digits)


def totp_generator(inputs, schema):
    key = _b32_decode(inputs.get("secret"))
    digits = int(f.clamp(f.numval(inputs.get("digits"), 6), 6, 8))
    period = int(f.clamp(f.numval(inputs.get("period"), 30), 1, 300))
    algo = str(inputs.get("algorithm") or "sha1").lower()
    if algo not in ("sha1", "sha256", "sha512"):
        algo = "sha1"
    now = int(time.time())
    counter = now // period
    code = _hotp(key, counter, digits, algo)
    remaining = period - (now % period)
    text = ("{}\n\nDigits        {}\nPeriod        {} s\nAlgorithm     {}\n"
            "Valid for     {} s\nCounter       {}").format(
        code, digits, period, algo.upper(), remaining, counter)
    return _out("TOTP code", text, summary=code)


# --------------------------------------------------------------------------- #
# RSA key generation (pure stdlib)
# --------------------------------------------------------------------------- #
_SMALL_PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47,
                 53, 59, 61, 67, 71, 73, 79, 83, 89, 97]


def _is_probable_prime(n, rounds=12):
    if n < 2:
        return False
    for p in _SMALL_PRIMES:
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _gen_prime(bits):
    while True:
        n = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if _is_probable_prime(n):
            return n


def _rsa_key(bits):
    e = 65537
    half = bits // 2
    while True:
        p = _gen_prime(half)
        q = _gen_prime(bits - half)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        if math.gcd(e, phi) != 1:
            continue
        n = p * q
        d = pow(e, -1, phi)
        return {"n": n, "e": e, "d": d, "p": p, "q": q}


def _der_len(n):
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def _der_int(x):
    b = x.to_bytes((x.bit_length() + 7) // 8 or 1, "big")
    if b[0] & 0x80:
        b = b"\x00" + b
    return b"\x02" + _der_len(len(b)) + b


def _der_seq(*parts):
    body = b"".join(parts)
    return b"\x30" + _der_len(len(body)) + body


def _pem(label, der):
    b64 = base64.b64encode(der).decode()
    lines = "\n".join(b64[i:i + 64] for i in range(0, len(b64), 64))
    return "-----BEGIN {}-----\n{}\n-----END {}-----".format(label, lines, label)


def _mpint(x):
    b = x.to_bytes((x.bit_length() + 7) // 8 or 1, "big")
    if b[0] & 0x80:
        b = b"\x00" + b
    return struct.pack(">I", len(b)) + b


def _ssh_str(s):
    b = s.encode("utf-8")
    return struct.pack(">I", len(b)) + b


def _ssh_public(key, comment):
    blob = _ssh_str("ssh-rsa") + _mpint(key["e"]) + _mpint(key["n"])
    return "ssh-rsa {} {}".format(base64.b64encode(blob).decode(), comment or "toolbox")


def _rsa_private_pem(key):
    der = _der_seq(_der_int(0), _der_int(key["n"]), _der_int(key["e"]), _der_int(key["d"]),
                   _der_int(key["p"]), _der_int(key["q"]),
                   _der_int(key["d"] % (key["p"] - 1)), _der_int(key["d"] % (key["q"] - 1)),
                   _der_int(pow(key["q"], -1, key["p"])))
    return _pem("RSA PRIVATE KEY", der)


def _rsa_public_pem(key):
    der = _der_seq(_der_int(key["n"]), _der_int(key["e"]))
    return _pem("RSA PUBLIC KEY", der)


def _bits(inputs, default=1024):
    v = int(f.numval(inputs.get("bits"), default))
    return v if v in (1024, 2048, 3072) else default


def rsa_key_generator(inputs, schema):
    bits = _bits(inputs)
    key = _rsa_key(bits)
    text = ("# {}-bit RSA key pair (generated locally)\n\n{}\n\n{}").format(
        bits, _rsa_private_pem(key), _rsa_public_pem(key))
    return _out("RSA key pair", text, summary="{}-bit".format(bits))


def ssh_key_generator(inputs, schema):
    bits = _bits(inputs)
    key = _rsa_key(bits)
    comment = str(inputs.get("comment") or "toolbox@localhost")
    pub = _ssh_public(key, comment)
    text = ("# OpenSSH public key ({}-bit RSA)\n\n{}").format(bits, pub)
    return _out("SSH public key", text, summary=pub[:40] + "…")


def key_pair_generator(inputs, schema):
    bits = _bits(inputs)
    key = _rsa_key(bits)
    comment = str(inputs.get("comment") or "toolbox@localhost")
    text = ("# Public key\n{}\n\n# Private key\n{}").format(
        _ssh_public(key, comment), _rsa_private_pem(key))
    return _out("Key pair", text, summary="{}-bit".format(bits))


# --------------------------------------------------------------------------- #
# chmod
# --------------------------------------------------------------------------- #
def _symbolic_to_octal(sym):
    if not re.fullmatch(r"[rwxstST-]{9}", sym):
        return None
    value = 0
    for triad in range(3):
        bits = 0
        a, b, c = sym[triad * 3:triad * 3 + 3]
        if a in "r": bits |= 4
        if b in "w": bits |= 2
        if c in "x": bits |= 1
        if c in "sS" and triad < 2:
            bits |= 4  # setuid / setgid
        if c in "tT" and triad == 2:
            bits |= 1  # sticky is reported separately below
        value |= bits << (6 - triad * 3)
    # special bits
    special = 0
    if sym[2] in "sS":
        special |= 4
    if sym[5] in "sS":
        special |= 2
    if sym[8] in "tT":
        special |= 1
    return "{}{:03o}".format(special, value & 0o777)


def _octal_to_symbolic(octal):
    special = int(octal[:-3] or "0", 8)
    perms = int(octal[-3:], 8)
    out = []
    for triad in range(3):
        bits = (perms >> (6 - triad * 3)) & 7
        part = ("r" if bits & 4 else "-") + ("w" if bits & 2 else "-")
        if triad < 2:
            if bits & 1:
                part += "s" if special & (4 if triad == 0 else 2) else "x"
            else:
                part += "S" if special & (4 if triad == 0 else 2) else "-"
        else:
            if bits & 1:
                part += "t" if special & 1 else "x"
            else:
                part += "T" if special & 1 else "-"
        out.append(part)
    return "".join(out)


def chmod_calculator(inputs, schema):
    raw = str(inputs.get("mode") or "755").strip()
    octal = None
    symbolic = None
    m = re.fullmatch(r"0?([0-7]{3,4})", raw)
    if m:
        octal = m.group(1)[-4:]
        if len(octal) == 4:
            symbolic = _octal_to_symbolic(octal)
        else:
            symbolic = _octal_to_symbolic("0" + octal)
            octal = octal  # keep 3-digit display form
    elif re.fullmatch(r"[rwxstST-]{9}", raw):
        symbolic = raw
        octal = _symbolic_to_octal(raw)
    else:
        return _out("chmod", "Unrecognised mode '{}'. Use a numeric mode like 755 or "
                    "a symbolic mode like rwxr-xr-x.".format(raw), summary="invalid")
    numeric = octal.lstrip("0") or "0"
    numeric = "{:0>3}".format(numeric)
    text = ("Mode      {}\nNumeric   {}\nSymbolic  {}\n\n"
            "Owner  {}   Group  {}   Other  {}\n\n"
            "$ chmod {} file").format(
        raw, numeric, symbolic, symbolic[0:3], symbolic[3:6], symbolic[6:9],
        numeric if m else symbolic)
    return _out("chmod {}".format(numeric), text, summary=numeric)


# --------------------------------------------------------------------------- #
# simple cipher (clearly not for secrets)
# --------------------------------------------------------------------------- #
def _keystream(key, nonce, length):
    out = b""
    counter = 0
    while len(out) < length:
        out += hashlib.sha256(key + nonce + struct.pack(">I", counter)).digest()
        counter += 1
    return out[:length]


def encrypt_text(inputs, schema):
    plaintext = str(inputs.get("text") if inputs.get("text") is not None else "")
    passphrase = str(inputs.get("passphrase") or "")
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(8)
    key = hashlib.sha256(salt + passphrase.encode("utf-8")).digest()
    data = plaintext.encode("utf-8")
    ct = bytes(a ^ b for a, b in zip(data, _keystream(key, nonce, len(data))))
    token = base64.b64encode(salt + nonce + ct).decode()
    text = ("{}\n\n# Simple XOR cipher — obfuscation only, not for real secrets.").format(token)
    return _out("Encrypted", text, summary=token[:32] + "…")


def decrypt_text(inputs, schema):
    passphrase = str(inputs.get("passphrase") or "")
    token = re.sub(r"\s+", "", str(inputs.get("text") or ""))
    try:
        blob = base64.b64decode(token, validate=True)
    except Exception:  # noqa: BLE001
        return _out("Decrypted", "Invalid ciphertext: not valid base64.", summary="error")
    if len(blob) < 24:
        return _out("Decrypted", "Invalid ciphertext: too short.", summary="error")
    salt, nonce, ct = blob[:16], blob[16:24], blob[24:]
    key = hashlib.sha256(salt + passphrase.encode("utf-8")).digest()
    pt = bytes(a ^ b for a, b in zip(ct, _keystream(key, nonce, len(ct))))
    try:
        result = pt.decode("utf-8")
    except UnicodeDecodeError:
        result = "(wrong passphrase — bytes are not valid UTF-8)"
    return _out("Decrypted", result, summary=result[:60])


# --------------------------------------------------------------------------- #
# JWT
# --------------------------------------------------------------------------- #
def _b64url_decode(part):
    part = part or ""
    part += "=" * (-len(part) % 4)
    return base64.urlsafe_b64decode(part.encode("utf-8"))


def _b64url_encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def jwt_decoder(inputs, schema):
    token = str(inputs.get("token") or "").strip()
    parts = token.split(".")
    lines = []
    try:
        header = json.loads(_b64url_decode(parts[0])) if len(parts) > 0 else {}
        lines.append("Header:\n" + json.dumps(header, indent=2, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        lines.append("Header: (could not decode)")
    try:
        payload = json.loads(_b64url_decode(parts[1])) if len(parts) > 1 else {}
        lines.append("Payload:\n" + json.dumps(payload, indent=2, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        lines.append("Payload: (could not decode)")
    if len(parts) > 2 and parts[2]:
        try:
            sig = _b64url_decode(parts[2])
            lines.append("Signature: {} ({} bytes)\n\n# Not verified — decode only.".format(
                sig.hex(), len(sig)))
        except Exception:  # noqa: BLE001
            lines.append("Signature: {}".format(parts[2]))
    else:
        lines.append("Signature: (none)")
    return _out("JWT decoded", "\n\n".join(lines), summary="{} part(s)".format(len(parts)))


_JWT_ALGS = {"HS256": "sha256", "HS384": "sha384", "HS512": "sha512"}


def jwt_generator(inputs, schema):
    payload_raw = str(inputs.get("payload") or "")
    secret = str(inputs.get("secret") or "")
    alg = str(inputs.get("algorithm") or "HS256").upper()
    if alg not in _JWT_ALGS and alg != "NONE":
        alg = "HS256"
    try:
        payload = json.loads(payload_raw) if payload_raw.strip() else {"sub": "1234567890", "name": "John Doe"}
    except Exception:  # noqa: BLE001
        return _out("JWT", "Invalid JSON payload:\n{}".format(payload_raw), summary="invalid JSON")
    header = {"alg": "none" if alg == "NONE" else alg, "typ": "JWT"}
    h = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = "{}.{}".format(h, p)
    if alg == "NONE":
        token = signing_input + "."
    else:
        sig = hmac.new(secret.encode("utf-8"), signing_input.encode("utf-8"),
                       getattr(hashlib, _JWT_ALGS[alg])).digest()
        token = signing_input + "." + _b64url_encode(sig)
    text = ("{}\n\nAlgorithm  {}\nSigned     {}".format(
        token, header["alg"], "no" if alg == "NONE" else "yes"))
    return _out("JWT", text, summary=token[:40] + "…")


# --------------------------------------------------------------------------- #
TOOLS = [
    _schema("password-generator", "Password Generator",
            "Create a strong random password with your choice of character classes.",
            "password generator, strong password, random password",
            inputs=[{"id": "length", "label": "Length", "type": "number", "default": 16,
                     "min": 4, "max": 128, "step": 1, "slider": True},
                    {"id": "lowercase", "label": "Lowercase (a-z)", "type": "checkbox", "default": True},
                    {"id": "uppercase", "label": "Uppercase (A-Z)", "type": "checkbox", "default": True},
                    {"id": "digits", "label": "Digits (0-9)", "type": "checkbox", "default": True},
                    {"id": "symbols", "label": "Symbols (!@#$…)", "type": "checkbox", "default": False},
                    {"id": "exclude_ambiguous", "label": "Exclude look-alike characters", "type": "checkbox", "default": False}]),
    _schema("passphrase-generator", "Passphrase Generator",
            "Build a memorable passphrase from a built-in word list.",
            "passphrase generator, diceware, memorable password",
            inputs=[{"id": "words", "label": "Words", "type": "number", "default": 4,
                     "min": 2, "max": 12, "step": 1, "slider": True},
                    {"id": "separator", "label": "Separator", "type": "select", "default": "-",
                     "options": [{"value": "-", "label": "Hyphen (-)"}, {"value": "space", "label": "Space"},
                                 {"value": ".", "label": "Dot (.)"}, {"value": "_", "label": "Underscore (_)"}]},
                    {"id": "capitalize", "label": "Capitalise words", "type": "checkbox", "default": False},
                    {"id": "add_number", "label": "Append a number", "type": "checkbox", "default": True}]),
    _schema("pin-generator", "PIN Generator", "Generate a random numeric PIN.",
            "pin generator, random pin, numeric code",
            inputs=[{"id": "length", "label": "Digits", "type": "number", "default": 4,
                     "min": 3, "max": 16, "step": 1, "slider": True},
                    {"id": "grouped", "label": "Group in fours", "type": "checkbox", "default": False}]),
    _schema("secret-generator", "Secret Generator",
            "Generate URL-safe, base64 or hex secrets using a cryptographically secure source.",
            "secret generator, api key, token generator",
            inputs=[{"id": "length", "label": "Bytes", "type": "number", "default": 32,
                     "min": 8, "max": 128, "step": 1, "slider": True},
                    {"id": "count", "label": "How many", "type": "number", "default": 1,
                     "min": 1, "max": 20, "step": 1},
                    {"id": "format", "label": "Format", "type": "select", "default": "urlsafe",
                     "options": [{"value": "urlsafe", "label": "URL-safe"}, {"value": "base64", "label": "Base64"},
                                 {"value": "hex", "label": "Hex"}]}]),
    _schema("hash-generator", "Hash Generator", "Compute MD5, SHA-1, SHA-256 or SHA-512 of any text.",
            "hash generator, md5, sha1, sha256, sha512",
            inputs=[{"id": "text", "label": "Text", "type": "textarea", "rows": 6,
                     "default": "The quick brown fox jumps over the lazy dog",
                     "placeholder": "Type the text to hash…"},
                    {"id": "algorithm", "label": "Algorithm", "type": "select", "default": "sha256",
                     "options": [{"value": "md5", "label": "MD5"}, {"value": "sha1", "label": "SHA-1"},
                                 {"value": "sha256", "label": "SHA-256"}, {"value": "sha512", "label": "SHA-512"}]}]),
    _schema("totp-generator", "TOTP Generator",
            "Generate a time-based one-time password (RFC 6238) from a base32 secret.",
            "totp generator, authenticator, 2fa, rfc6238",
            inputs=[{"id": "secret", "label": "Base32 secret", "type": "text", "default": "JBSWY3DPEHPK3PXP"},
                    {"id": "digits", "label": "Digits", "type": "select", "default": "6",
                     "options": [{"value": "6", "label": "6 digits"}, {"value": "8", "label": "8 digits"}]},
                    {"id": "period", "label": "Period (seconds)", "type": "number", "default": 30,
                     "min": 1, "max": 300, "step": 1},
                    {"id": "algorithm", "label": "Algorithm", "type": "select", "default": "sha1",
                     "options": [{"value": "sha1", "label": "SHA-1"}, {"value": "sha256", "label": "SHA-256"},
                                 {"value": "sha512", "label": "SHA-512"}]}]),
    _schema("ssh-key-generator", "SSH Key Generator",
            "Generate a real RSA key pair and print the OpenSSH public key.",
            "ssh key generator, openssh, rsa public key",
            inputs=[{"id": "bits", "label": "Key size", "type": "select", "default": "1024",
                     "options": [{"value": "1024", "label": "1024-bit"}, {"value": "2048", "label": "2048-bit"}]},
                    {"id": "comment", "label": "Comment", "type": "text", "default": "toolbox@localhost"}]),
    _schema("key-pair-generator", "Key Pair Generator",
            "Generate an RSA key pair with an OpenSSH public key and PEM private key.",
            "key pair generator, public private key, rsa",
            inputs=[{"id": "bits", "label": "Key size", "type": "select", "default": "1024",
                     "options": [{"value": "1024", "label": "1024-bit"}, {"value": "2048", "label": "2048-bit"}]},
                    {"id": "comment", "label": "Comment", "type": "text", "default": "toolbox@localhost"}]),
    _schema("rsa-key-generator", "RSA Key Generator",
            "Generate a fresh RSA private and public key in PEM format.",
            "rsa key generator, pem, private key, public key",
            inputs=[{"id": "bits", "label": "Key size", "type": "select", "default": "1024",
                     "options": [{"value": "1024", "label": "1024-bit"}, {"value": "2048", "label": "2048-bit"},
                                 {"value": "3072", "label": "3072-bit"}]}]),
    _schema("chmod-calculator", "chmod Calculator",
            "Convert between numeric (755) and symbolic (rwxr-xr-x) file permissions.",
            "chmod calculator, file permissions, unix mode",
            inputs=[{"id": "mode", "label": "Mode", "type": "text", "default": "755",
                     "placeholder": "e.g. 755, 0644 or rwxr-xr-x"}]),
    _schema("encrypt-text", "Encrypt Text",
            "Obfuscate text with a passphrase using a simple XOR cipher. Not for real secrets.",
            "encrypt text, xor cipher, passphrase",
            inputs=[{"id": "text", "label": "Text", "type": "textarea", "rows": 5,
                     "default": "Meet me at noon.", "placeholder": "Text to encrypt…"},
                    {"id": "passphrase", "label": "Passphrase", "type": "text", "default": "hunter2"}]),
    _schema("decrypt-text", "Decrypt Text",
            "Reverse the output of the Encrypt Text tool using the same passphrase.",
            "decrypt text, xor cipher, passphrase",
            inputs=[{"id": "text", "label": "Ciphertext", "type": "textarea", "rows": 5,
                     "placeholder": "Paste ciphertext…"},
                    {"id": "passphrase", "label": "Passphrase", "type": "text", "default": "hunter2"}]),
    _schema("jwt-decoder", "JWT Decoder",
            "Decode a JWT header and payload without verifying the signature.",
            "jwt decoder, json web token, decode",
            inputs=[{"id": "token", "label": "Token", "type": "textarea", "rows": 6,
                     "placeholder": "Paste a JWT…",
                     "default": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIn0.abc"}]),
    _schema("jwt-generator", "JWT Generator",
            "Create a JWT from a JSON payload, signed with an HMAC secret or left unsigned.",
            "jwt generator, json web token, hs256",
            inputs=[{"id": "payload", "label": "Payload (JSON)", "type": "textarea", "rows": 6,
                     "default": "{\"sub\": \"1234567890\", \"name\": \"John Doe\"}"},
                    {"id": "secret", "label": "Secret", "type": "text", "default": "my-secret"},
                    {"id": "algorithm", "label": "Algorithm", "type": "select", "default": "HS256",
                     "options": [{"value": "HS256", "label": "HS256"}, {"value": "HS384", "label": "HS384"},
                                 {"value": "HS512", "label": "HS512"}, {"value": "NONE", "label": "None (unsigned)"}]}]),
]

TOOL_ENGINES = {
    "password-generator": password_generator,
    "passphrase-generator": passphrase_generator,
    "pin-generator": pin_generator,
    "secret-generator": secret_generator,
    "hash-generator": hash_generator,
    "totp-generator": totp_generator,
    "ssh-key-generator": ssh_key_generator,
    "key-pair-generator": key_pair_generator,
    "rsa-key-generator": rsa_key_generator,
    "chmod-calculator": chmod_calculator,
    "encrypt-text": encrypt_text,
    "decrypt-text": decrypt_text,
    "jwt-decoder": jwt_decoder,
    "jwt-generator": jwt_generator,
}
