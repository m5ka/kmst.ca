from django.db.models import CharField, ImageField, TextField
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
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

    # Longer passages. Shorter text is under "Translations" in the CMS.
    banner_domain_heading = CharField(
        "first heading", max_length=128, default="Meiniti kmst.ca nās wārantim"
    )
    banner_domain_text = TextField(
        "first text",
        default="Neudanti aiwē saitās Kasnanīs Kmstaimares kmst.ca-lndenamm. Frai "
        "Iswām dailinti leudinām margatjām, sagi aiwē tkistātifalkām (anitamfalkām) "
        "ar arni saitames wārants santm.",
    )
    banner_https_heading = CharField(
        "second heading", max_length=128, default="Tnkā esti kī saitām"
    )
    banner_https_text = TextField(
        "second text",
        default="Arniti https:// Iswām jugantm Je kam wāranti saitami, ar Iswām "
        "gebantm tnkē margatjām.",
    )
    register_intro = TextField(
        "registration introduction",
        default="Da qrantm neudarm Mēn Samiteis, trfēti Iswām tfalits-samiteis a "
        "rūnās ufafikiteis, nā skale anjants staitei en da Iswām tkistātim slālei "
        "fikmari. Gētas esti sanjē ainas neudār ad tfalitm.",
        help_text="Above the registration form",
    )
    register_help = TextField(
        "registration help",
        default="Ibē nemants ne stai Iswām fikmar, we jau witrauktā esti rūnā, rādi "
        "kam kmstaimari ad iskantm neujām.",
        help_text="Below the registration form, for people without a valid letter",
    )
    no_citizen_text = TextField(
        "account without a citizen ID",
        default="Esti Mēn Samitis ad tfalitms Kasnanīs. Jugalas nēsti Iswām neudār "
        "se kam flaknei tfalites, aukei ne stainti Iswe geldā.",
        help_text="Explains why e.g. staff accounts can't use Mēn Samitis",
    )

    panels = [
        FieldPanel("logo"),
        FieldPanel("subtitle"),
        FieldPanel("colour_scheme"),
        FieldPanel("footer_links", icon="list-ul"),
        FieldPanel("copyright"),
        MultiFieldPanel(
            [
                FieldPanel("banner_domain_heading"),
                FieldPanel("banner_domain_text"),
                FieldPanel("banner_https_heading"),
                FieldPanel("banner_https_text"),
            ],
            heading="Official website explanation",
            help_text="Opens from the strip at the top of every page",
        ),
        MultiFieldPanel(
            [
                FieldPanel("register_intro"),
                FieldPanel("register_help"),
                FieldPanel("no_citizen_text"),
            ],
            heading="Mēn Samitis",
        ),
    ]
