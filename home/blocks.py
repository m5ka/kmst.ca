import re

from wagtail.blocks import (
    CharBlock,
    ChoiceBlock,
    IntegerBlock,
    ListBlock,
    RichTextBlock,
    StreamBlock,
    StructBlock,
    StructValue,
    TextBlock,
)

from kmstca.blocks import LinkBlock
from kmstca.constants import CardStyle, NoticeLevel, ServiceStatus


class SectionBlock(StructBlock):
    """Base for full-width homepage bands."""

    heading = CharBlock(required=False)
    anchor = CharBlock(
        required=False,
        help_text="Optional ID so the section can be linked to, e.g. 'services'",
    )


class NoticeBlock(StructBlock):
    level = ChoiceBlock(choices=NoticeLevel.choices, default=NoticeLevel.CAUTION)
    title = CharBlock()
    message = RichTextBlock(features=["bold", "italic", "link"])

    class Meta:
        icon = "warning"
        template = "home/blocks/notice.html"


class ServicesBlock(SectionBlock):
    intro = TextBlock(required=False)
    services_per_topic = IntegerBlock(default=4, min_value=0, max_value=12)

    def get_context(self, value, parent_context=None):
        from infodesk.models import CategoryPage, ContentPage

        context = super().get_context(value, parent_context)
        page = (parent_context or {}).get("page")
        categories = (
            list(CategoryPage.objects.live().child_of(page)) if page is not None else []
        )
        limit = value.get("services_per_topic") or 0
        for category in categories:
            category.top_services = (
                ContentPage.objects.live()
                .child_of(category)
                .order_by("subcategory__sort_order", "title")[:limit]
                if limit
                else []
            )
        context["categories"] = categories
        return context

    class Meta:
        icon = "folder-open-inverse"
        template = "home/blocks/services.html"
        help_text = "Cards for every topic (category page) below the homepage"


class QuickTaskBlock(StructBlock):
    status = ChoiceBlock(choices=ServiceStatus.choices, default=ServiceStatus.ONLINE)
    status_label = CharBlock(help_text="e.g. 'Fully online'")
    title = CharBlock()
    meta = CharBlock(required=False, help_text="e.g. 'About 5 minutes · free'")
    link = LinkBlock()


class QuickTasksBlock(SectionBlock):
    tasks = ListBlock(QuickTaskBlock())

    class Meta:
        icon = "time"
        template = "home/blocks/quick_tasks.html"


class FeatureCardBlock(StructBlock):
    style = ChoiceBlock(choices=CardStyle.choices, default=CardStyle.RED)
    highlight = CharBlock(required=False, help_text="Large text, e.g. '1 day'")
    title = CharBlock()
    text = TextBlock(required=False)
    link = LinkBlock(required=False)


class FeatureBandBlock(SectionBlock):
    intro = TextBlock(required=False)
    cards = ListBlock(FeatureCardBlock())
    button = LinkBlock(required=False)

    class Meta:
        icon = "pick"
        template = "home/blocks/feature_band.html"
        help_text = "Dark band with large highlight cards"


class LifeEventBlock(StructBlock):
    icon = CharBlock(help_text="BoxIcons class, e.g. 'bx-home'")
    title = CharBlock()
    meta = CharBlock(required=False, help_text="e.g. '7 steps · 4 agencies'")
    link = LinkBlock()


class LifeEventsBlock(SectionBlock):
    intro = TextBlock(required=False)
    events = ListBlock(LifeEventBlock())

    class Meta:
        icon = "user"
        template = "home/blocks/life_events.html"


class NewsBlock(SectionBlock):
    count = IntegerBlock(default=7, min_value=1, max_value=20)

    def get_context(self, value, parent_context=None):
        from news.constants import NewsCategory
        from news.models import Article, ArticleIndex

        context = super().get_context(value, parent_context)
        articles = list(
            Article.objects.live()
            .exclude(category=NewsCategory.OPINION)
            .select_related("image")
            .order_by("-first_published_at")[: value.get("count") or 7]
        )
        context["featured"] = articles[0] if articles else None
        context["articles"] = articles[1:]
        context["news_categories"] = [
            (category.value, category.label)
            for category in NewsCategory
            if any(article.category == category for article in articles[1:])
        ]
        context["article_index"] = ArticleIndex.objects.live().first()
        return context

    class Meta:
        icon = "doc-full"
        template = "home/blocks/news.html"
        help_text = "Latest articles, with the newest one featured"


class QuestionBlock(StructBlock):
    question = CharBlock()
    answer = RichTextBlock(features=["bold", "italic", "link"])
    links = ListBlock(LinkBlock(), default=[])


class ContactStructValue(StructValue):
    def tel(self) -> str:
        """The number in a form usable in a tel: link."""
        return re.sub(r"[^\d+]", "", self.get("number") or "")


class ContactBlock(StructBlock):
    title = CharBlock(required=False, help_text="Leave empty to hide the contact box")
    label = CharBlock(required=False, help_text="e.g. 'Citizen helpline'")
    number = CharBlock(required=False)
    hours = CharBlock(required=False)
    links = ListBlock(LinkBlock(), default=[])

    class Meta:
        value_class = ContactStructValue


class HelpBlock(SectionBlock):
    intro = TextBlock(required=False)
    questions = ListBlock(QuestionBlock())
    contact = ContactBlock()

    class Meta:
        icon = "help"
        template = "home/blocks/help.html"


class LinkColumnsBlock(SectionBlock):
    columns = ListBlock(ListBlock(LinkBlock()), help_text="Up to three columns")

    class Meta:
        icon = "list-ul"
        template = "home/blocks/link_columns.html"


class HomePageBlocks(StreamBlock):
    notice = NoticeBlock()
    services = ServicesBlock()
    quick_tasks = QuickTasksBlock()
    feature_band = FeatureBandBlock()
    life_events = LifeEventsBlock()
    news = NewsBlock()
    help = HelpBlock()
    link_columns = LinkColumnsBlock()
