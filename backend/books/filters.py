import django_filters
from rest_framework.filters import OrderingFilter

from .models import Genre, Listing
from .text import filter_search


class MarketFilter(django_filters.FilterSet):
    """
    Query parameters for GET /api/market/ (repeat a parameter to allow several values):
      language=EN&language=HE      condition=NEW&condition=GOOD      genre=<id>&genre=<id>
      is_bundle=true|false         min_price=10   max_price=50
      search=jrr tolkien           title / series / author, also of the books inside a bundle; every word must
                                   match, ignoring capitals, accents and symbols (books/text.py)
    """

    search = django_filters.CharFilter(method="filter_search")

    language = django_filters.MultipleChoiceFilter(choices=Listing.Language.choices)
    condition = django_filters.MultipleChoiceFilter(choices=Listing.Condition.choices)
    genre = django_filters.ModelMultipleChoiceFilter(field_name="genres", queryset=Genre.objects.all(), distinct=True)
    is_bundle = django_filters.BooleanFilter()
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")

    class Meta:
        model = Listing
        fields = ["search", "language", "condition", "genre", "is_bundle", "min_price", "max_price"]

    def filter_search(self, queryset, name, value):
        return filter_search(queryset, value)


class MarketOrderingFilter(OrderingFilter):
    """?ordering=price | -price | newest (default). Ties are broken by id so pages never repeat a listing."""

    ALIASES = {"newest": "-created_at", "oldest": "created_at"}

    def get_ordering(self, request, queryset, view):
        param = request.query_params.get(self.ordering_param)
        ordering = [self.ALIASES[param]] if param in self.ALIASES else super().get_ordering(request, queryset, view)
        return [*ordering, "-id"]
