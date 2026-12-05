from django.db.models import CharField, ImageField
from wagtail.admin.panels import FieldPanel
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.fields import StreamField

from kmstca.blocks import FooterColumnBlock
from kmstca.constants import Colour


@register_setting
class SiteSettings(BaseSiteSetting):
    logo = ImageField(
        blank=True, help_text="Leave empty to use the cherry blossom emblem"
    )
    subtitle = CharField(
        max_length=64,
        blank=True,
        default="kmst.ca",
        help_text="Shown below the site name in the header and footer. "
        "Leave empty to hide it.",
    )
    colour_scheme = CharField(max_length=32, choices=Colour.choices, default=Colour.RED)
    footer_links = StreamField(
        [("column", FooterColumnBlock())],
        blank=True,
        help_text="Link columns shown in the footer",
    )
    copyright = CharField(
        max_length=64, blank=True, help_text="Copyright holder shown in the footer"
    )

    panels = [
        FieldPanel("logo"),
        FieldPanel("subtitle"),
        FieldPanel("colour_scheme"),
        FieldPanel("footer_links", icon="list-ul"),
        FieldPanel("copyright"),
    ]
