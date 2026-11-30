"""Account blueprint: display name and password maintenance."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user

from app.extensions import db
from app.forms import ChangePasswordForm, DisplayNameForm

account_bp = Blueprint("account", __name__)


@account_bp.route("/account", methods=["GET", "POST"])
@login_required
def account_page():
    name_form = DisplayNameForm()
    password_form = ChangePasswordForm()

    if request.method == "POST":
        is_password_submit = (
            request.form.get("form_type") == "password"
            or "current_password" in request.form
            or "new_password" in request.form
        )

        if is_password_submit:
            name_form.display_name.data = current_user.display_name
            if password_form.validate():
                if not current_user.check_password(password_form.current_password.data):
                    password_form.current_password.errors.append(
                        "That isn't your current password."
                    )
                else:
                    user = current_user._get_current_object()
                    user.set_password(password_form.new_password.data)
                    user.auth_version += 1
                    db.session.commit()

                    session.permanent = True
                    session["auth_version"] = user.auth_version
                    login_user(user)
                    flash("Password updated. Other sessions have been signed out.", "success")
                    return redirect(url_for("account.account_page"))
        else:
            if name_form.validate():
                current_user.display_name = name_form.display_name.data
                db.session.commit()
                flash("Display name updated.", "success")
                return redirect(url_for("account.account_page"))
    else:
        name_form.display_name.data = current_user.display_name

    return render_template(
        "account.html",
        user=current_user,
        name_form=name_form,
        password_form=password_form,
    )
