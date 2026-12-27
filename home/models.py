from functools import cached_property

from django.db.models import SET_NULL, CharField, ForeignKey, TextField
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.blocks import CharBlock, StreamValue
from wagtail.fields import StreamField
from wagtail.models import Page

from home.blocks import HomePageBlocks
from kmstca.text import text

FIXED_BACKGROUNDS = {"notice": "tint", "feature_band": "coal"}


class HomePage(Page):
    heading = CharField(max_length=511)
    lede = TextField(blank=True, help_text="Short introduction below the heading")
    kicker_label = CharField(
        max_length=32, blank=True, help_text="Badge above the heading, e.g. 'New'"
    )
    kicker_text = CharField(
        max_length=128, blank=True, help_text="Announcement shown next to the badge"
    )
    kicker_page = ForeignKey(
        "wagtailcore.Page",
        null=True,
        blank=True,
        on_delete=SET_NULL,
        related_name="+",
        help_text="Optional page the announcement links to",
    )
    search_placeholder = CharField(
        max_length=128,
        blank=True,
        help_text="Hint shown in the empty search box, e.g. 'What do you need to do?'",
    )
    popular_searches = StreamField(
        [("search", CharBlock(icon="search"))],
        blank=True,
        help_text="Search shortcuts shown below the search box",
    )
    body = StreamField(HomePageBlocks(), blank=True)

    content_panels = Page.content_panels + [
        MultiFieldPanel(
            [
                FieldPanel("heading"),
                FieldPanel("lede"),
                FieldPanel("kicker_label"),
                FieldPanel("kicker_text"),
                FieldPanel("kicker_page"),
                FieldPanel("search_placeholder"),
                FieldPanel("popular_searches"),
            ],
            heading="Hero",
            icon="home",
        ),
        FieldPanel("body", icon="pilcrow"),
    ]
    max_count = 1

    @cached_property
    def sections(self):
        """The homepage bands. Until an editor fills in the body, fall back to the
        topic cards and latest news, as the homepage showed before."""
        if self.body:
            return self.body
        stream_block = self.body.stream_block
        return StreamValue(
            stream_block,
            [
                ("services", stream_block.child_blocks["services"].get_default()),
                (
                    "news",
                    stream_block.child_blocks["news"].to_python(
                        {"heading": text("news.latest")}
                    ),
                ),
            ],
        )

    @cached_property
    def bands(self):
        """(section, background) pairs. Backgrounds alternate automatically so
        neighbouring bands never share one: plain and tint take turns, while the
        notice (tint) and feature band (coal) keep their own and count as
        neighbours."""
        from news.constants import NewsCategory
        from news.models import Article

        has_news = None
        bands = []
        previous = None
        for section in self.sections:
            if section.block_type == "news":
                if has_news is None:
                    has_news = (
                        Article.objects.live()
                        .exclude(category=NewsCategory.OPINION)
                        .exists()
                    )
                if not has_news:
                    continue  # renders nothing, so it mustn't take a turn
            background = FIXED_BACKGROUNDS.get(section.block_type)
            if background is None:
                background = "tint" if previous == "plain" else "plain"
            bands.append((section, background))
            previous = background
        return bands
