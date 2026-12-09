from django import template
from django.core.cache import cache

from questions.sidebar import POPULAR_TAGS_KEY, TOP_MEMBERS_KEY, popular_tags, top_members

register = template.Library()


@register.inclusion_tag("core/includes/sidebar.html")
def community_sidebar():
    return {
        "tags": cache.get_or_set(POPULAR_TAGS_KEY, popular_tags),
        "authors": cache.get_or_set(TOP_MEMBERS_KEY, top_members),
    }
