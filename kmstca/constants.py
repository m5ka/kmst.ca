from django.db.models import TextChoices


class Colour(TextChoices):
    """Accent colours drawn from the flag: red leads, with blossom rose, sun gold,
    leaf green and slate alongside."""

    RED = "red", "Flag red"
    ROSE = "rose", "Blossom rose"
    GOLD = "gold", "Sun gold"
    GREEN = "green", "Leaf green"
    SLATE = "slate", "Slate"


class ImageSize(TextChoices):
    THUMBNAIL = "thumb", "Thumbnail"
    FULL = "full", "Full"


class CardStyle(TextChoices):
    RED = "red", "Red"
    WHITE = "white", "White"
    PINK = "pink", "Blossom pink"


class ServiceStatus(TextChoices):
    ONLINE = "positive", "Fully online"
    APPOINTMENT = "caution", "Appointment needed"
    INFORMATION = "information", "Information"


class NoticeLevel(TextChoices):
    INFORMATION = "information", "Information"
    CAUTION = "caution", "Caution"
    NEGATIVE = "negative", "Urgent"
    POSITIVE = "positive", "Good news"
