"""Allkit — Flask application factory."""
from flask import Flask, jsonify, render_template

from .config import Config
from .registry import registry
from .calculators.categories import CATEGORY_ICONS
from .toolbox.categories import TOOLBOX_CATEGORIES

ICONS = dict(CATEGORY_ICONS)
ICONS.update({c["key"]: c.get("icon", "circle") for c in TOOLBOX_CATEGORIES})


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.sort_keys = False

    if not registry._loaded:
        registry.load()

    app.extensions["registry"] = registry

    # ---- blueprints ------------------------------------------------------- #
    from .blueprints.main import bp as main_bp
    from .blueprints.calculators import bp as calc_bp
    from .blueprints.tools import bp as catalog_bp
    from .blueprints.api import bp as api_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(calc_bp)
    app.register_blueprint(catalog_bp)
    app.register_blueprint(api_bp)

    # ---- jinja helpers ---------------------------------------------------- #
    from .engine import format as fmt

    app.jinja_env.filters["money"] = fmt.money
    app.jinja_env.filters["short"] = fmt.short
    app.jinja_env.filters["num"] = fmt.num
    app.jinja_env.globals["site_name"] = app.config["SITE_NAME"]
    app.jinja_env.globals["site_tagline"] = app.config.get("SITE_TAGLINE", "")
    app.jinja_env.globals["site_url"] = app.config["SITE_URL"]
    app.jinja_env.globals["registry"] = registry
    app.jinja_env.globals["categories"] = registry.categories
    app.jinja_env.globals["tool_icon"] = lambda k: ICONS.get(k, "circle")

    def sidebar_categories():
        """Categories with tools first (alphabetical), then empty 'soon' ones (alphabetical)."""
        return sorted(registry.categories, key=lambda c: (0 if c["tools"] else 1, c["title"].lower()))

    app.jinja_env.globals["sidebar_categories"] = sidebar_categories
    app.jinja_env.globals["adsense_client"] = app.config.get("ADSENSE_CLIENT", "")
    app.jinja_env.globals["ga_id"] = app.config.get("GA_ID", "")

    # ---- error handlers --------------------------------------------------- #
    @app.errorhandler(404)
    def not_found(_e):
        return render_template("404.html"), 404

    @app.route("/healthz")
    def healthz():
        return jsonify({"ok": True, "app": app.config["SITE_NAME"], "tools": len(registry.tools)})

    return app
