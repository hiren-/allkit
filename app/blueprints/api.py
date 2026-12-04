"""JSON API: live compute, search and exports for every tool."""
import csv
import io

from flask import Blueprint, Response, jsonify, request

from ..engine.inputs import coerce_inputs
from ..registry import registry

bp = Blueprint("api", __name__, url_prefix="/api")


def _schema(category, slug):
    return registry.get(category, slug)


def _compute(schema, payload):
    values = coerce_inputs(schema, (payload or {}).get("inputs"))
    fn = registry.engines.get(schema["engine"])
    if not fn:
        raise RuntimeError("Engine '{}' not implemented".format(schema["engine"]))
    return values, fn(values, schema)


@bp.route("/compute/<category>/<slug>", methods=["POST"])
def compute(category, slug):
    schema = _schema(category, slug)
    if not schema:
        return jsonify({"ok": False, "error": "Unknown tool"}), 404
    try:
        values, vm = _compute(schema, request.get_json(silent=True) or {})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"ok": False, "error": str(exc)}), 400
    return jsonify({"ok": True, "viewModel": vm, "inputs": values})


@bp.route("/search")
def search():
    return jsonify({"ok": True, "results": registry.search(request.args.get("q", ""), limit=40)})


# --------------------------------------------------------------------------- #
# exports
# --------------------------------------------------------------------------- #
def _summary_rows(vm):
    rows = [["Allkit export"]]
    sm = vm.get("summary")
    if sm:
        rows.append([sm.get("label", "Result"), sm.get("value", "")])
        if sm.get("sub"):
            rows.append(["", sm["sub"]])
    for c in vm.get("cards", []) or []:
        rows.append([c.get("label", ""), c.get("value", "")])
    for s in vm.get("stats", []) or []:
        rows.append([s.get("label", ""), s.get("value", "")])
    if vm.get("output"):
        rows.append([])
        rows.append([vm["output"].get("label", "Output")])
        rows.append([vm["output"].get("text", "")])
    return rows


def _primary_table(vm):
    tables = vm.get("tables") or {}
    if not tables:
        return None, None
    for key in (vm.get("exportTables") or list(tables.keys())):
        if key in tables:
            return key, tables[key]
    return None, None


def _csv_bytes(vm):
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in _summary_rows(vm):
        writer.writerow(row)
    writer.writerow([])
    _, table = _primary_table(vm)
    if table:
        if table.get("title"):
            writer.writerow([table["title"]])
        writer.writerow(table["columns"])
        for r in table["rows"]:
            writer.writerow(r)
    return buf.getvalue().encode("utf-8-sig")


def _xlsx_bytes(vm, title):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    header_font = Font(bold=True)
    fill = PatternFill("solid", fgColor="EEF0FF")
    r = 1
    for row in _summary_rows(vm):
        for c, val in enumerate(row, start=1):
            cell = ws.cell(row=r, column=c, value=val)
            if c == 1 and row and r > 1:
                cell.font = header_font
        r += 1
    for name, table in (vm.get("tables") or {}).items():
        sheet = wb.create_sheet(title=(name[:28] or "Table"))
        for c, col in enumerate(table["columns"], start=1):
            cell = sheet.cell(row=1, column=c, value=col)
            cell.font = header_font
            cell.fill = fill
        for ri, row in enumerate(table["rows"], start=2):
            for ci, val in enumerate(row, start=1):
                sheet.cell(row=ri, column=ci, value=val)
        for c in range(1, len(table["columns"]) + 1):
            sheet.column_dimensions[sheet.cell(row=1, column=c).column_letter].width = 16
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


@bp.route("/export/<fmt>/<category>/<slug>", methods=["POST"])
def export(fmt, category, slug):
    schema = _schema(category, slug)
    if not schema:
        return jsonify({"ok": False, "error": "Unknown tool"}), 404
    try:
        _, vm = _compute(schema, request.get_json(silent=True) or {})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"ok": False, "error": str(exc)}), 400
    base = slug
    if fmt == "csv":
        return Response(_csv_bytes(vm), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename={}.csv".format(base)})
    if fmt in ("xlsx", "excel"):
        return Response(_xlsx_bytes(vm, schema.get("title", base)),
                        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": "attachment; filename={}.xlsx".format(base)})
    return jsonify({"ok": False, "error": "Unsupported format '{}'".format(fmt)}), 400
