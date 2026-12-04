"""Coerce raw request values into the types a schema asks for."""
from .format import numval


def coerce_inputs(schema, raw):
    """Return a clean ``{id: value}`` dict, falling back to each field's default."""
    raw = raw or {}
    out = {}
    for field in schema.get("inputs", []):
        fid = field["id"]
        ftype = field.get("type", "number")
        value = raw.get(fid, field.get("default"))
        if ftype in ("number", "slider", "range"):
            value = numval(value, numval(field.get("default"), 0.0))
            if field.get("min") is not None and value < field["min"]:
                value = numval(field["min"], value)
            if field.get("max") is not None and value > field["max"]:
                value = numval(field["max"], value)
        elif ftype == "checkbox":
            value = bool(value)
        elif ftype in ("radio", "select"):
            options = field.get("options", [])
            keys = [o["value"] if isinstance(o, dict) else o for o in options]
            if keys and value not in keys:
                value = field.get("default", keys[0])
        else:
            value = "" if value is None else value
        out[fid] = value
    return out
