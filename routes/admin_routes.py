"""
Admin routes — dashboard, component management, user management.
Protected by login_required + admin_required decorators.
"""
from flask import Blueprint, render_template, redirect, url_for, request, flash, session, jsonify
from functools import wraps
from database.db import db
from models.component import Component
from models.link      import Link
from models.user      import User
from models.build     import Build

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id") or not session.get("is_admin"):
            flash("Admin access required.", "danger")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated


@admin_bp.route("/")
@admin_required
def dashboard():
    from sqlalchemy import func
    cat_counts = dict(db.session.query(Component.category, func.count(Component.id)).group_by(Component.category).all())
    stats = {
        "components":  Component.query.count(),
        "users":       User.query.count(),
        "builds":      Build.query.count(),
        "links":       Link.query.count(),
        "by_category": cat_counts,
    }
    components = Component.query.order_by(Component.category, Component.name).all()
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/dashboard.html", stats=stats, components=components, users=users)


@admin_bp.route("/components")
@admin_required
def manage_components():
    category = request.args.get("category", "")
    search   = request.args.get("search", "")
    q = Component.query
    if category:
        q = q.filter_by(category=category)
    if search:
        q = q.filter(Component.name.ilike(f"%{search}%"))
    components = q.order_by(Component.category, Component.name).all()
    categories = db.session.query(Component.category).distinct().all()
    return render_template("admin/manage_components.html",
                           components=components,
                           categories=[c[0] for c in categories],
                           search=search, active_category=category)


@admin_bp.route("/components/add", methods=["POST"])
@admin_required
def add_component():
    c = Component(
        name=request.form["name"], brand=request.form["brand"],
        category=request.form["category"], price=int(request.form["price"]),
        specs=request.form.get("specs", ""),
    )
    db.session.add(c)
    db.session.commit()
    flash(f"Component '{c.name}' added.", "success")
    return redirect(url_for("admin.manage_components"))


@admin_bp.route("/components/edit/<int:cid>", methods=["POST"])
@admin_required
def edit_component(cid):
    c = Component.query.get_or_404(cid)
    c.name     = request.form["name"]
    c.brand    = request.form["brand"]
    c.category = request.form["category"]
    c.price    = int(request.form["price"])
    c.specs    = request.form.get("specs", "")
    db.session.commit()
    flash(f"Component '{c.name}' updated.", "success")
    return redirect(url_for("admin.manage_components"))


@admin_bp.route("/components/delete/<int:cid>", methods=["POST"])
@admin_required
def delete_component(cid):
    c = Component.query.get_or_404(cid)
    db.session.delete(c)
    db.session.commit()
    flash(f"Deleted '{c.name}'.", "warning")
    return redirect(url_for("admin.manage_components"))


@admin_bp.route("/components/<int:cid>/links")
@admin_required
def get_links(cid):
    links = Link.query.filter_by(component_id=cid).all()
    return jsonify({"links": [l.to_dict() for l in links]})


@admin_bp.route("/components/<int:cid>/links/add", methods=["POST"])
@admin_required
def add_link(cid):
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({"error": "Invalid data"}), 400
    link = Link(
        component_id=cid,
        store_name=data.get("store_name", ""),
        url=data.get("url", ""),
        price=float(data.get("price", 0)),
    )
    db.session.add(link)
    db.session.commit()
    return jsonify({"message": "Link added.", "link": link.to_dict()})


@admin_bp.route("/links/<int:lid>/delete", methods=["POST"])
@admin_required
def delete_link(lid):
    link = Link.query.get_or_404(lid)
    db.session.delete(link)
    db.session.commit()
    return jsonify({"message": "Link deleted."})


@admin_bp.route("/users/<int:uid>/delete", methods=["POST"])
@admin_required
def delete_user(uid):
    if uid == session.get("user_id"):
        return jsonify({"error": "Cannot delete your own account."}), 400
    user = User.query.get_or_404(uid)
    # Delete user's builds too
    Build.query.filter_by(user_id=uid).delete()
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": f"User '{user.username}' deleted."})


@admin_bp.route("/users/<int:uid>/toggle-admin", methods=["POST"])
@admin_required
def toggle_admin(uid):
    if uid == session.get("user_id"):
        return jsonify({"error": "Cannot change your own admin status."}), 400
    user = User.query.get_or_404(uid)
    user.is_admin = not user.is_admin
    db.session.commit()
    return jsonify({"message": "Updated.", "is_admin": user.is_admin})
