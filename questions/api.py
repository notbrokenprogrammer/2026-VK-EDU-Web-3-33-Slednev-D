from functools import wraps
from time import time

import jwt
from django.conf import settings
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .forms import AcceptedAnswerForm, VoteForm
from .models import Answer, Question
from .pagination import ANSWERS_PER_PAGE


def authenticated_post(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if request.method != "POST":
            response = JsonResponse({"error": "Требуется POST."}, status=405)
            response["Allow"] = "POST"
            return response
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Войдите в аккаунт и повторите действие."}, status=401)
        return view(request, *args, **kwargs)
    return wrapped


def invalid(form):
    return JsonResponse({"error": " ".join(str(message) for errors in form.errors.values() for message in errors)}, status=400)


@authenticated_post
@transaction.atomic
def vote(request, pk, model):
    form = VoteForm(request.POST)
    if not form.is_valid():
        return invalid(form)
    target = model.objects.select_for_update().filter(pk=pk).first()
    if target is None:
        return JsonResponse({"error": "Запись не найдена."}, status=404)
    try:
        result = form.save(target, request.user)
    except ValidationError as error:
        return JsonResponse({"error": error.messages[0]}, status=409)
    return JsonResponse(result)


@authenticated_post
@transaction.atomic
def accept(request, pk):
    question = Question.objects.select_for_update().filter(pk=pk).first()
    if question is None:
        return JsonResponse({"error": "Вопрос не найден."}, status=404)
    if request.user.pk != question.author_id:
        return JsonResponse({"error": "Выбрать ответ может только автор вопроса."}, status=403)
    form = AcceptedAnswerForm(request.POST, question)
    if not form.is_valid():
        return invalid(form)
    return JsonResponse(form.save())


@require_safe
def search(request):
    term = request.GET.get("q", "").strip()[:100]
    questions = Question.objects.search(term)[:5] if len(term) >= 2 else []
    return JsonResponse({"results": [{"title": question.title, "url": question.get_absolute_url()} for question in questions]})


@require_safe
@never_cache
def live_token(request):
    if not settings.CENTRIFUGO_TOKEN_KEY:
        return JsonResponse({"error": "Обновления отключены."}, status=503)
    user_id = str(request.user.pk) if request.user.is_authenticated else ""
    token = jwt.encode({"sub": user_id, "exp": int(time()) + 3600}, settings.CENTRIFUGO_TOKEN_KEY, algorithm="HS256")
    return JsonResponse({"token": token})


@require_safe
@never_cache
def answer_update(request, question_id, answer_id):
    question = get_object_or_404(Question, pk=question_id)
    answers = Answer.objects.for_question(question, request.user)
    answer = get_object_or_404(answers, pk=answer_id)

    paginator = Paginator(question.answers.all().order_by("pk"), ANSWERS_PER_PAGE)
    page = paginator.page(1)
    page.visible_numbers = paginator.get_elided_page_range(1)
    return JsonResponse({
        "html": render_to_string("questions/includes/answer-card.html", {"answer": answer, "question": question}, request),
        "count": paginator.count,
        "pagination": render_to_string("questions/includes/pagination.html", {
            "page_obj": page, "label": "Страницы ответов", "fragment": "#answers",
        }, request),
    })
