from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.contrib.auth import get_user_model
from django.db.models import Count, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Greatest
from django.utils import timezone

from .models import Answer, Question, Tag

POPULAR_TAGS_KEY = "sidebar:popular-tags"
TOP_MEMBERS_KEY = "sidebar:top-members"


def popular_tags():
    since = timezone.now() - relativedelta(months=3)
    tags = Tag.objects.annotate(uses=Count("questions", filter=Q(questions__created_at__gte=since)))
    return list(tags.filter(uses__gt=0).order_by("-uses", "name")[:10])


def top_members():
    since = timezone.now() - timedelta(days=7)

    def best_score(model):
        entries = model.objects.filter(author_id=OuterRef("pk"), created_at__gte=since)
        return Subquery(entries.annotate(score=Sum("likes__value", default=0)).order_by("-score").values("score")[:1])

    # В PostgreSQL Greatest пропускает NULL, если у участника есть только вопросы или только ответы.
    members = get_user_model().objects.alias(score=Greatest(best_score(Question), best_score(Answer)))
    return list(members.filter(score__isnull=False).order_by("-score", "username").values_list("username", flat=True)[:10])
