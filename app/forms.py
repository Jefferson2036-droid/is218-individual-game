"""Flask-WTF forms for authentication and account management."""

from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired, EqualTo, Length


def _strip_string(value):
    return value.strip() if isinstance(value, str) else value


class SignUpForm(FlaskForm):
    username = StringField(
        "Username",
        filters=[_strip_string],
        validators=[
            DataRequired(message="Username is required."),
            Length(min=2, max=30, message="Username must be between 2 and 30 characters."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=6, message="Password must be at least 6 characters."),
        ],
    )


class SignInForm(FlaskForm):
    username = StringField(
        "Username",
        filters=[_strip_string],
        validators=[DataRequired(message="Username is required.")],
    )
    password = PasswordField("Password", validators=[DataRequired(message="Password is required.")])


class DisplayNameForm(FlaskForm):
    display_name = StringField(
        "Display name",
        filters=[_strip_string],
        validators=[
            DataRequired(message="Display name cannot be blank."),
            Length(min=1, max=20, message="Display name must be between 1 and 20 characters."),
        ],
    )


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField(
        "Current password",
        validators=[DataRequired(message="Current password is required.")],
    )
    new_password = PasswordField(
        "New password",
        validators=[
            DataRequired(message="New password is required."),
            Length(min=8, message="New password must be at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[
            DataRequired(message="Please confirm your new password."),
            EqualTo("new_password", message="New passwords do not match."),
        ],
    )
