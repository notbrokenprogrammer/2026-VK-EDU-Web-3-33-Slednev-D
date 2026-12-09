from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Answer, AnswerLike, Question, Tag
from .sidebar import POPULAR_TAGS_KEY, TOP_MEMBERS_KEY
from .tasks import email_question_author, update_popular_tags, update_top_members
from .templatetags.community import community_sidebar


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    CENTRIFUGO_API_KEY="test-api-key",
)
class Homework5Tests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        users = get_user_model().objects
        self.author = users.create_user("question-author", "author@example.org")
        self.reader = users.create_user("reader")
        self.question = Question.objects.create(author=self.author, title="Вопрос про Django", text="Индекс PostgreSQL")

    def test_search_matches_title_and_body_and_suggests_partial_word(self):
        url = reverse("questions:search")
        for term in ("django", "postgres", "django postgres"):
            response = self.client.get(url, {"q": term})
            self.assertEqual(response.json()["results"], [
                {"title": self.question.title, "url": self.question.get_absolute_url()},
            ])
        self.assertEqual(self.client.get(url, {"q": "| &"}).json()["results"], [])

    def test_sidebar_uses_recent_content_and_refreshes_both_keys(self):
        tag = Tag.objects.create(name="django")
        self.question.tags.add(tag)
        old_author = get_user_model().objects.create_user("old-author")
        old_question = Question.objects.create(author=old_author, title="Старый вопрос")
        Question.objects.filter(pk=old_question.pk).update(created_at=timezone.now() - timedelta(days=100))
        old_question.tags.add(Tag.objects.create(name="old"))
        answer = Answer.objects.create(author=self.reader, question=self.question, text="Ответ")
        AnswerLike.objects.create(answer=answer, user=self.author, value=1)

        self.assertEqual(community_sidebar(), {"tags": [tag], "authors": ["reader", "question-author"]})
        with self.assertNumQueries(0):
            community_sidebar()
        cache.clear()
        update_popular_tags()
        update_top_members()
        self.assertEqual(cache.get(POPULAR_TAGS_KEY), [tag])
        self.assertEqual(cache.get(TOP_MEMBERS_KEY), ["reader", "question-author"])

    def test_new_answer_queues_tasks_and_can_be_loaded_as_a_card(self):
        self.client.force_login(self.reader)
        with (
            patch("questions.views.publish_answer.delay") as publish,
            patch("questions.views.email_question_author.delay") as email,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client.post(self.question.get_absolute_url(), {"text": "Первый ответ"})
        self.assertEqual(response.status_code, 302)
        answer = self.question.answers.get()
        publish.assert_called_once_with(self.question.pk, answer.pk)
        email.assert_called_once_with(answer.pk)

        update_url = reverse("questions:answer-update", args=[self.question.pk, answer.pk])
        update = self.client.get(update_url).json()
        self.assertEqual(update["count"], 1)
        self.assertIn("Первый ответ", update["html"])
        self.assertIn(f'id="answer-{answer.pk}"', update["html"])

        email_question_author(answer.pk)
        self.assertEqual(mail.outbox[0].to, [self.author.email])
        self.assertIn(f"#answer-{answer.pk}", mail.outbox[0].body)
