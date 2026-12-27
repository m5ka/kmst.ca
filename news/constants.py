from django.db.models import TextChoices

from kmstca.text import text_lazy


class NewsCategory(TextChoices):
    POLITICS = "politics", text_lazy("news.category.politics")
    WORLD = "world", text_lazy("news.category.world")
    SCIENCE = "science", text_lazy("news.category.science")
    CULTURE = "culture", text_lazy("news.category.culture")
    ENVIRONMENT = "environment", text_lazy("news.category.environment")
    BUSINESS = "business", text_lazy("news.category.business")
    CRIME = "crime", text_lazy("news.category.crime")
    SPORTS = "sports", text_lazy("news.category.sports")
    OPINION = "opinion", text_lazy("news.category.opinion")


def news_category_choices():
    """For model fields: given as a function, so that migrations refer to it
    instead of containing the labels, which can be edited in the CMS."""
    return NewsCategory.choices
