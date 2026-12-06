from collections.abc import Callable
from typing import Any

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, MultipleFileField
from wtforms import (
    BooleanField,
    EmailField,
    Field,
    PasswordField,
    RadioField,
    SelectChoice,
    SelectField,
    StringField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    Optional,
    Regexp,
    ValidationError,
)

from app.models import MAX_BIO_CHARS, MAX_GOAL_CENTS, Post, PostCategory, PostKind, ReportReason
from app.moderation import (
    is_flagged,
    is_objectionable,
    objectionable_username,
    staff_like,
    update_flagged_keywords,
    without_hidden_characters,
)
from app.money import format_cents, parse_dollars
from app.payment_links import normalize_cashapp, normalize_paypal, normalize_venmo, pay_options
from app.photos import MAX_PHOTOS, PhotoError, process
from app.regions import US_STATES


def _lower(value: str | None) -> str | None:
    return value.strip().lower() if value else value


def _strip_to_none(value: str | None) -> str | None:
    # Browsers send line breaks as CRLF, and Postgres text can't hold NUL.
    return (value or "").replace("\r\n", "\n").replace("\x00", "").strip() or None


def _visible_only(value: str | None) -> str | None:
    return without_hidden_characters(value) if value else value


# For words on the objectionable list (#355). It doesn't repeat the word back.
NOT_ALLOWED = "Some of that wording isn't allowed on Yearnly. Please change it."


class SignupForm(FlaskForm):
    username = StringField(
        "Username",
        filters=[_lower],
        validators=[
            DataRequired(message="Choose a username."),
            Length(min=3, max=30, message="Usernames are 3 to 30 characters."),
            Regexp(r"^[a-z0-9_.]+$", message="Use letters, numbers, dots, and underscores."),
        ],
    )

    def validate_username(self, field: Field) -> None:
        name = field.data or ""
        if not name.strip("._"):
            raise ValidationError("Use at least one letter or number.")
        if staff_like(name):
            raise ValidationError("That username is reserved. Choose another.")
        if objectionable_username(name):
            raise ValidationError("That username isn't allowed. Choose another.")

    email = EmailField(
        "Email",
        filters=[_lower],
        validators=[
            DataRequired(message="Enter your email."),
            Email(check_deliverability=False, message="Enter a valid email address."),
            # Reset's limit, which keeps "reset:" and the email inside its 254-character
            # throttle column, so every account can ask for a reset (#362).
            Length(max=240, message="Emails here are up to 240 characters."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Choose a password."),
            Length(min=8, max=128, message="Passwords are 8 to 128 characters."),
        ],
    )
    confirm = PasswordField(
        "Confirm password",
        validators=[
            DataRequired(message="Type your password again."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    adult = BooleanField(
        "I'm 18 or older and agree to the Terms and Privacy Policy",
        validators=[
            DataRequired(
                message="You need to be 18 or older and agree to the Terms and Privacy Policy."
            )
        ],
    )


class LoginForm(FlaskForm):
    identifier = StringField(
        "Username or email",
        filters=[_lower],
        validators=[
            DataRequired(message="Enter your username or email."),
            Length(max=254, message="That's longer than any username or email here."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Enter your password."),
            Length(max=128, message="Passwords are up to 128 characters."),
        ],
    )


class ResetRequestForm(FlaskForm):
    email = EmailField(
        "Email",
        filters=[_lower],
        validators=[
            DataRequired(message="Enter your email."),
            Email(check_deliverability=False, message="Enter a valid email address."),
            Length(max=240, message="Emails here are up to 240 characters."),
        ],
    )


class ResetPasswordForm(FlaskForm):
    password = PasswordField(
        "New password",
        validators=[
            DataRequired(message="Choose a password."),
            Length(min=8, max=128, message="Passwords are 8 to 128 characters."),
        ],
    )
    confirm = PasswordField(
        "Confirm new password",
        validators=[
            DataRequired(message="Type your password again."),
            EqualTo("password", message="Passwords must match."),
        ],
    )


def _handle_field(label: str, normalize: Callable[[str | None], str | None], hint: str) -> Any:
    def check(form: FlaskForm, field: Field) -> None:
        try:
            field.data = normalize(field.data)
        except ValueError:
            raise ValidationError(hint) from None
        # Everyone sees it on the profile and the post (#355).
        if field.data and objectionable_username(field.data.lstrip("$@")):
            raise ValidationError(NOT_ALLOWED)

    return StringField(
        label, filters=[_strip_to_none], validators=[Optional(), check], description=hint
    )


class ProfileForm(FlaskForm):
    city = StringField(
        "City",
        # Text-direction and zero-width characters could disguise what a city shows (#355).
        filters=[_visible_only, _strip_to_none],
        validators=[Length(max=80, message="City names are up to 80 characters.")],
    )
    state = SelectField(
        "State",
        choices=[SelectChoice("", "Choose a state")]
        + [SelectChoice(code, name) for code, name in US_STATES.items()],
        validate_choice=True,
    )
    cashapp_handle = _handle_field(
        "Cash App",
        normalize_cashapp,
        "Your $cashtag: up to 20 letters or numbers, with at least one letter.",
    )
    venmo_handle = _handle_field(
        "Venmo", normalize_venmo, "Your @username: 5 to 30 letters, numbers, - or _."
    )
    paypal_handle = _handle_field(
        "PayPal", normalize_paypal, "Your paypal.me name: up to 20 letters or numbers."
    )
    bio = TextAreaField(
        "About you",
        filters=[_strip_to_none],
        validators=[
            Length(max=MAX_BIO_CHARS, message=f"Up to {MAX_BIO_CHARS} characters."),
        ],
        description=f"A line or two people see on your posts. Up to {MAX_BIO_CHARS} characters.",
    )

    def validate_bio(self, field: Field) -> None:
        if field.data and is_flagged(field.data):
            raise ValidationError(
                "Keep it about you. Business, startup, and investment asks aren't allowed."
            )
        if field.data and is_objectionable(field.data):
            raise ValidationError(NOT_ALLOWED)

    def validate_city(self, field: Field) -> None:
        if field.data and is_objectionable(field.data):
            raise ValidationError(NOT_ALLOWED)

    def validate_state(self, field: Field) -> None:
        if bool(self.city.data) != bool(field.data):
            raise ValidationError("Enter both a city and a state, or neither.")


class PostForm(FlaskForm):
    kind = RadioField(
        "This is a",
        choices=[
            SelectChoice(PostKind.NEED.value, "Need"),
            SelectChoice(PostKind.WANT.value, "Want"),
        ],
        validators=[DataRequired(message="Choose Need or Want.")],
    )
    category = SelectField(
        "Category",
        choices=[SelectChoice("", "Choose a category")]
        + [SelectChoice(c.value, c.label) for c in PostCategory],
        validators=[DataRequired(message="Choose a category.")],
        validate_choice=True,
    )
    title = StringField(
        "Title",
        filters=[_strip_to_none],
        validators=[
            DataRequired(message="Give your post a title."),
            Length(min=3, max=80, message="Titles are 3 to 80 characters."),
        ],
    )
    body = TextAreaField(
        "Your story",
        filters=[_strip_to_none],
        validators=[
            DataRequired(message="Tell people what it's for."),
            Length(min=10, max=2000, message="Your story needs 10 to 2,000 characters."),
        ],
        description="What it's for and why. Be honest; people can see your history.",
    )
    goal = StringField(
        "Goal amount",
        filters=[_strip_to_none],
        validators=[DataRequired(message="Enter a goal amount.")],
        description=f"Up to {format_cents(MAX_GOAL_CENTS)}.",
    )
    photos = MultipleFileField(
        "Photos",
        description=f"1 to {MAX_PHOTOS} photos, up to 8 MB each: JPG, PNG, or WebP. "
        "We remove their location data.",
    )
    accept_rules = BooleanField("I agree to the Community Rules")

    goal_cents = 0
    photo_data: list[bytes]

    def __init__(self, *args: Any, require_rules: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.require_rules = require_rules

    def validate_photos(self, field: Field) -> None:
        # Each of the five boxes is its own file input, so empty boxes arrive as empty files.
        uploads = [upload for upload in field.data or [] if getattr(upload, "filename", "")]
        if not uploads:
            raise ValidationError("Add at least one photo.")
        if len(uploads) > MAX_PHOTOS:
            raise ValidationError(f"Add up to {MAX_PHOTOS} photos.")
        try:
            self.photo_data = [process(upload.stream) for upload in uploads]
        except PhotoError as error:
            raise ValidationError(str(error)) from error

    def validate_accept_rules(self, field: Field) -> None:
        if self.require_rules and not field.data:
            raise ValidationError("You need to agree to the Community Rules to post.")

    def validate_goal(self, field: Field) -> None:
        try:
            cents = parse_dollars(field.data)
        except ValueError:
            raise ValidationError("Enter a dollar amount, like 120 or 45.50.") from None
        if cents <= 0:
            raise ValidationError("The goal has to be more than $0.")
        if cents > MAX_GOAL_CENTS:
            raise ValidationError(
                f"Goals are capped at {format_cents(MAX_GOAL_CENTS)}. Yearnly is for "
                "everyday wants and needs."
            )
        self.goal_cents = cents


class GiftForm(FlaskForm):
    amount = StringField(
        "Amount", filters=[_strip_to_none], validators=[DataRequired(message="Enter an amount.")]
    )
    method = SelectField(
        "Paid with",
        validators=[DataRequired(message="Pick the app you used.")],
        validate_choice=True,
    )
    payer_name = StringField(
        "Name on your app (optional)",
        # The poster reads it to match the gift, so nothing may reorder or hide it (#355).
        filters=[_visible_only, _strip_to_none],
        validators=[Optional(), Length(max=60, message="Names are up to 60 characters.")],
    )

    amount_cents = 0
    max_cents = MAX_GOAL_CENTS

    def validate_amount(self, field: Field) -> None:
        try:
            cents = parse_dollars(field.data)
        except ValueError:
            raise ValidationError("Enter an amount like 20 or 12.50.") from None
        if cents <= 0:
            raise ValidationError("The amount has to be more than $0.")
        if cents > self.max_cents:
            raise ValidationError(
                f"Gifts to this post can be up to {format_cents(self.max_cents)}."
            )
        self.amount_cents = cents

    def validate_payer_name(self, field: Field) -> None:
        # The poster sees it when confirming the gift.
        if field.data and is_objectionable(field.data):
            raise ValidationError(NOT_ALLOWED)

    @classmethod
    def for_post(cls, post: Post) -> "GiftForm":
        form = cls()
        apps = [SelectChoice(o.method.value, o.label) for o in pay_options(post.user)]
        # With only one app there's nothing to choose.
        form.method.choices = apps if len(apps) == 1 else [SelectChoice("", "Choose app"), *apps]
        form.max_cents = post.goal_cents
        return form


class ResultsUpdateForm(FlaskForm):
    note = TextAreaField(
        "Your update",
        filters=[_strip_to_none],
        validators=[
            DataRequired(message="Tell people how it went."),
            Length(min=20, max=2000, message="Your update needs 20 to 2,000 characters."),
        ],
        description="At least 20 characters.",
    )
    photo = FileField(
        "Photo (optional)",
        description="One photo of how it went, up to 8 MB. Never a receipt. "
        "We remove its location data.",
    )
    photo_data: bytes | None = None

    def validate_photo(self, field: Field) -> None:
        upload = field.data
        # The note is checked first; with it refused, the photo would be dropped anyway.
        if not upload or not getattr(upload, "filename", "") or self.note.errors:
            return
        try:
            self.photo_data = process(upload.stream)
        except PhotoError as error:
            raise ValidationError(str(error)) from error

    def validate_note(self, field: TextAreaField) -> None:
        # Runs even when Length has already refused the note, so an oversized body
        # is never scanned (#158).
        if not field.data or len(field.data) > 2000:
            return
        words = update_flagged_keywords(field.data)
        if words:
            raise ValidationError(
                f"“{words[0]}” reads like fundraising, which isn't allowed here. "
                "Tell people how the help was used."
            )
        if is_objectionable(field.data):
            raise ValidationError(NOT_ALLOWED)


class DeleteAccountForm(FlaskForm):
    password = PasswordField(
        "Your password",
        validators=[
            DataRequired(message="Enter your password."),
            Length(max=128, message="Passwords are up to 128 characters."),
        ],
    )


class ReportForm(FlaskForm):
    reason = RadioField(
        "What's wrong?",
        choices=[SelectChoice(r.value, r.label) for r in ReportReason],
        validators=[DataRequired(message="Choose a reason.")],
    )
    details = TextAreaField(
        "Anything else we should know? (optional)",
        filters=[_strip_to_none],
        validators=[Length(max=500, message="Keep it under 500 characters.")],
    )


class EmptyForm(FlaskForm):
    pass
