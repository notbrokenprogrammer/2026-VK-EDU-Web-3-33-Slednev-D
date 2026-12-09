import json
from urllib.request import Request, urlopen

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail

from .models import Answer
from .pagination import ANSWERS_PER_PAGE
from .sidebar import POPULAR_TAGS_KEY, TOP_MEMBERS_KEY, popular_tags, top_members


@shared_task
def update_popular_tags():
    cache.set(POPULAR_TAGS_KEY, popular_tags())


@shared_task
def update_top_members():
    cache.set(TOP_MEMBERS_KEY, top_members())


@shared_task
def publish_answer(question_id, answer_id):
    body = json.dumps({"channel": f"answers:{question_id}", "data": {"answerId": answer_id}})
    request = Request(settings.CENTRIFUGO_API_URL, data=body.encode(), headers={
        "Content-Type": "application/json",
        "X-API-Key": settings.CENTRIFUGO_API_KEY,
    })
    with urlopen(request, timeout=5) as response:
        result = json.load(response)
    if "error" in result:
        raise RuntimeError(f"Centrifugo: {result['error']}")


@shared_task
def email_question_author(answer_id):
    answer = Answer.objects.select_related("question__author").filter(pk=answer_id).first()
    if answer is None or not answer.question.author.email:
        return
    question = answer.question
    link = settings.SITE_URL + answer.page_url(ANSWERS_PER_PAGE)
    send_mail(
        "Новый ответ на ваш вопрос",
        f"На вопрос «{question.title}» появился новый ответ.\n\n{link}",
        settings.DEFAULT_FROM_EMAIL,
        [question.author.email],
    )
