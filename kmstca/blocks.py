from django.core.exceptions import ValidationError
from wagtail.blocks import (
    CharBlock,
    ChoiceBlock,
    ListBlock,
    PageChooserBlock,
    RichTextBlock,
    StreamBlock,
    StructBlock,
    StructValue,
    URLBlock,
)
from wagtail.blocks.struct_block import StructBlockValidationError
from wagtail.images.blocks import ImageBlock

from kmstca.constants import ImageSize


class LinkStructValue(StructValue):
    def href(self) -> str | None:
        if page := self.get("page"):
            return page.url
        return self.get("url") or None

    def text(self) -> str:
        if label := self.get("label"):
            return label
        if page := self.get("page"):
            return page.title
        return self.get("url") or ""


class LinkBlock(StructBlock):
    """A link to either an internal page or an external URL.

    Use ``value.href`` and ``value.text`` in templates. When no label is given, the
    page title (or the URL) is used instead."""

    label = CharBlock(required=False)
    page = PageChooserBlock(required=False)
    url = URLBlock(required=False, label="URL")

    class Meta:
        icon = "link"
        value_class = LinkStructValue

    def __init__(self, *args, required: bool = True, **kwargs):
        self._link_required = required
        super().__init__(*args, **kwargs)

    def clean(self, value):
        value = super().clean(value)
        if value.get("page") and value.get("url"):
            raise StructBlockValidationError(
                block_errors={
                    "url": ValidationError("Choose either a page or a URL, not both.")
                }
            )
        if self._link_required and not (value.get("page") or value.get("url")):
            raise StructBlockValidationError(
                block_errors={"page": ValidationError("Choose a page or enter a URL.")}
            )
        return value


class FooterColumnBlock(StructBlock):
    heading = CharBlock()
    links = ListBlock(LinkBlock())

    class Meta:
        icon = "list-ul"


class CaptionedImageBlock(StructBlock):
    image = ImageBlock()
    caption = CharBlock(required=False)
    size = ChoiceBlock(choices=ImageSize.choices, default=ImageSize.FULL)

    class Meta:
        icon = "image"
        template = "blocks/image.html"


class QuoteBlock(StructBlock):
    text = RichTextBlock(features=["bold", "italic"])
    quotee = CharBlock(help_text="Who originally said or wrote this quote")
    quotee_qualifier = CharBlock(
        required=False,
        help_text=(
            "An optional qualifier for the quotee, such as their profession or role"
        ),
    )
    date = CharBlock(
        required=False,
        help_text="An optional date for when this quote was said or written",
    )
    context = CharBlock(
        required=False,
        help_text="An optional context for the quote, such as the work it comes from",
    )

    class Meta:
        icon = "openquote"
        template = "blocks/quote.html"


class KmstcaBlocks(StreamBlock):
    heading = CharBlock(icon="title", template="blocks/heading.html")
    subheading = CharBlock(icon="h2", template="blocks/subheading.html")
    paragraph = RichTextBlock(features=["bold", "italic", "ol", "ul", "hr", "link"])
    standout_text = RichTextBlock(
        features=["bold", "italic", "link"], template="blocks/standout_text.html"
    )
    image = CaptionedImageBlock()
    quote = QuoteBlock()
