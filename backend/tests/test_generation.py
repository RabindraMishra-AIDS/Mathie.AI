from email.message import Message
from typing import NoReturn

from pytest import MonkeyPatch

from app.config import Settings
from app.generation import PracticeGenerator
from app.llm import GeminiLLMClient, LLMClient, LLMProviderError
from app.models import PracticeProblem
from app.prompt_policy import build_generation_prompt
from app.retrieval import ExerciseChunk, ExerciseVectorStore


def test_default_google_model_is_available_generation_model() -> None:
    assert Settings().google_model == "gemini-flash-lite-latest"


class FakeLLMClient(LLMClient):
    def generate(
        self, context: ExerciseChunk, count: int
    ) -> list[tuple[str, str, str]]:
        assert context.exercise_id == 1
        return [
            (f"Solve equation {index}: x + y = {index + 2}", "Solution", "Explanation")
            for index in range(count)
        ]


def test_context_is_scoped_to_exercise() -> None:
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=2
    )

    assert chunk.exercise_id == 2
    assert chunk.page_start == 15
    assert chunk.page_end == 19
    assert "Practice Set 1.1" not in chunk.context
    assert "3a + 5b = 26" not in chunk.context
    assert "graph" in chunk.context.lower()


def test_all_registered_chapter_exercises_use_their_own_ranges() -> None:
    store = ExerciseVectorStore()
    expected_page_ranges = {
        "Linear Equations in Two Variables": [
            (11, 14),
            (15, 19),
            (20, 26),
            (27, 29),
            (30, 36),
        ],
        "Quadratic Equations": [
            (30, 34),
            (35, 36),
            (37, 39),
            (40, 43),
            (44, 50),
            (50, 52),
        ],
        "Arithmetic Progression": [
            (55, 61),
            (62, 66),
            (67, 72),
            (73, 78),
        ],
        "Financial Planning": [
            (81, 87),
            (88, 93),
            (93, 102),
            (103, 109),
        ],
        "Probability": [(113, 116), (116, 117), (118, 121), (122, 125)],
        "Statistics": [
            (129, 138),
            (139, 145),
            (146, 149),
            (150, 153),
            (153, 157),
            (158, 163),
        ],
    }

    for definition in store.chapter_definitions:
        assert [
            (exercise.page_start, exercise.page_end)
            for exercise in definition.chunks
        ] == expected_page_ranges[definition.chapter]
        assert definition.pdf_page_offset == (
            0 if definition.chapter == "Linear Equations in Two Variables" else 10
        )
        for exercise in definition.chunks:
            chunk = store.search(definition.chapter, exercise.exercise_id)

            assert chunk.chapter == definition.chapter
            assert chunk.exercise_id == exercise.exercise_id
            assert chunk.page_start == (
                exercise.page_start + definition.pdf_page_offset
            )
            assert chunk.page_end == exercise.page_end + definition.pdf_page_offset
            expected_context_end = (
                exercise.context_page_end
                if exercise.context_page_end is not None
                else exercise.page_end
            ) + definition.pdf_page_offset
            assert chunk.context_page_end == expected_context_end
            assert chunk.context.strip()
            assert "Practice Set" not in chunk.context
            assert "Problem Set" not in chunk.context


def test_overlapping_exercises_trim_previous_practice_set_content() -> None:
    store = ExerciseVectorStore()
    quadratic_application = store.search("Quadratic Equations", exercise_id=6)
    sample_space = store.search("Probability", exercise_id=2)
    frequency_polygon = store.search("Statistics", exercise_id=5)
    share_brokerage = store.search("Financial Planning", exercise_id=4)

    assert "Application of quadratic equation" in quadratic_application.context
    assert "Product of Pragati" not in quadratic_application.context
    assert "Sample Space" in sample_space.context
    assert "Practice Set 5.1" not in sample_space.context
    assert "Frequency polygon" in frequency_polygon.context
    assert "Practice Set 6.4" not in frequency_polygon.context
    assert "Brokerage and taxes on share trading" in share_brokerage.context
    assert "Problem Set 4A" not in share_brokerage.context


def test_prompt_includes_printed_and_pdf_page_ranges() -> None:
    chunk = ExerciseVectorStore().search("Quadratic Equations", exercise_id=1)
    prompt = build_generation_prompt(chunk, count=5)

    assert "Textbook pages: 30-34" in prompt
    assert "PDF pages: 40-44" in prompt


def test_generation_uses_the_selected_chapter_and_exercise_chunk() -> None:
    class ContextCheckingLLMClient(LLMClient):
        context: ExerciseChunk | None = None

        def generate(
            self, context: ExerciseChunk, count: int
        ) -> list[tuple[str, str, str]]:
            self.context = context
            keyword = context.pattern_keywords[0]
            return [
                (
                    f"Create an original {keyword} scenario with new values {index}.",
                    "Use the given data to calculate the requested result.",
                    f"Apply the selected exercise concept of {keyword}.",
                )
                for index in range(count)
            ]

    client = ContextCheckingLLMClient()
    response = PracticeGenerator(ExerciseVectorStore(), client).generate(
        "Probability", exercise=4, count=2
    )

    assert client.context is not None
    assert client.context.chapter == "Probability"
    assert client.context.exercise_id == 4
    assert client.context.page_start == 132
    assert client.context.page_end == 135
    assert client.context.context_page_end == 135
    assert response.chapter == "Probability"
    assert response.exercise == 4
    assert len(response.problems) == 2


def test_practice_set_context_excludes_textbook_questions() -> None:
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=5
    )

    assert "Practice Set 1.5" not in chunk.context
    assert "Two numbers differ by 3" not in chunk.context
    assert "application of simultaneous equations" in chunk.context.lower()


def test_generation_uses_fake_client_and_verifies_output() -> None:
    response = PracticeGenerator(ExerciseVectorStore(), FakeLLMClient()).generate(
        "Linear Equations in Two Variables", exercise=1, count=2
    )

    assert len(response.problems) == 2
    assert response.disclaimer.startswith("AI can make mistakes")
    assert not hasattr(response, "context")


def test_every_registered_fallback_passes_the_problem_verifier() -> None:
    store = ExerciseVectorStore()
    for definition in store.chapter_definitions:
        for exercise in definition.chunks:
            chunk = store.search(definition.chapter, exercise.exercise_id)

            PracticeGenerator._verify(
                chunk, [chunk.fallback_problem], expected_count=1
            )


def test_generation_uses_exercise_fallback_after_provider_failure() -> None:
    class ProviderFailureClient(LLMClient):
        def generate(
            self, context: ExerciseChunk, count: int
        ) -> list[tuple[str, str, str]]:
            raise LLMProviderError("Provider unavailable.", 503)

    response = PracticeGenerator(
        ExerciseVectorStore(), ProviderFailureClient()
    ).generate("Statistics", exercise=6, count=5)

    assert response.is_fallback is True
    assert len(response.problems) == 1
    assert "central angle" in response.problems[0].solution


def test_generation_uses_exercise_fallback_after_verification_retries() -> None:
    class InvalidOutputClient(LLMClient):
        calls = 0

        def generate(
            self, context: ExerciseChunk, count: int
        ) -> list[tuple[str, str, str]]:
            self.calls += 1
            return [("Unrelated question", "Solution", "Explanation")]

    client = InvalidOutputClient()
    response = PracticeGenerator(ExerciseVectorStore(), client).generate(
        "Probability", exercise=4, count=1
    )

    assert client.calls == 2
    assert response.is_fallback is True
    assert "probability" in response.problems[0].question


def test_generation_falls_back_when_output_uses_another_exercise_pattern() -> None:
    class MismatchedLLMClient(LLMClient):
        def generate(
            self, context: ExerciseChunk, count: int
        ) -> list[tuple[str, str, str]]:
            return [
                ("Evaluate the determinant | 1 2; 3 4 |", "Solution", "Explanation")
                for _ in range(count)
            ]

    response = PracticeGenerator(
        ExerciseVectorStore(), MismatchedLLMClient()
    ).generate("Linear Equations in Two Variables", exercise=1, count=1)

    assert response.is_fallback is True
    assert "simultaneous equations" in response.problems[0].question


def test_generation_retries_once_after_a_verification_failure() -> None:
    class RetryingLLMClient(LLMClient):
        calls = 0

        def generate(
            self, context: ExerciseChunk, count: int
        ) -> list[tuple[str, str, str]]:
            self.calls += 1
            if self.calls == 1:
                return [("Find the determinant", "Solution", "Explanation")]
            return [("Solve this simultaneous equation", "Solution", "Explanation")]

    client = RetryingLLMClient()
    response = PracticeGenerator(ExerciseVectorStore(), client).generate(
        "Linear Equations in Two Variables", exercise=1, count=1
    )

    assert client.calls == 2
    assert response.problems[0].question == "Solve this simultaneous equation"


def test_generation_rejects_a_question_copied_from_the_source_context() -> None:
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=1
    )
    copied_question = "Solve: 5x - 3y = 8 and 3x + y = 2."

    try:
        PracticeGenerator._verify(
            chunk,
            [
                PracticeProblem(
                    question=copied_question, solution="Solution", explanation="Solve"
                )
            ],
            expected_count=1,
        )
    except ValueError as error:
        assert "duplicates source material" in str(error)
    else:
        raise AssertionError("A copied source question should be rejected.")


def test_shared_prompt_policy_requires_original_questions() -> None:
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=5
    )
    prompt = build_generation_prompt(chunk, count=5)

    assert "Do not copy" in prompt
    assert "PDF pages: 30-36" in prompt


def test_provider_requires_google_ai_studio_key() -> None:
    client = GeminiLLMClient(Settings(google_api_key=None))
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=1
    )

    try:
        client.generate(chunk, count=1)
    except RuntimeError as error:
        assert "GOOGLE_API_KEY" in str(error)
    else:
        raise AssertionError("An unconfigured provider should fail explicitly.")


def test_provider_http_failures_are_safe_and_actionable(
    monkeypatch: MonkeyPatch,
) -> None:
    def reject_request(*args: object, **kwargs: object) -> NoReturn:
        from urllib.error import HTTPError

        raise HTTPError(
            url="https://example.test",
            code=400,
            msg="bad request",
            hdrs=Message(),
            fp=None,
        )

    monkeypatch.setattr("app.llm.request.urlopen", reject_request)
    client = GeminiLLMClient(Settings(google_api_key="test-key"))
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=1
    )

    try:
        client.generate(chunk, count=1)
    except LLMProviderError as error:
        assert error.status_code == 502
        assert str(error) == "The Gemini provider rejected the request (HTTP 400)."
        assert "test-key" not in str(error)
    else:
        raise AssertionError("A provider HTTP failure should be classified.")


def test_provider_rate_limit_is_not_reported_as_a_gateway_failure(
    monkeypatch: MonkeyPatch,
) -> None:
    def reject_request(*args: object, **kwargs: object) -> NoReturn:
        from urllib.error import HTTPError

        raise HTTPError(
            url="https://example.test",
            code=429,
            msg="quota exceeded",
            hdrs=Message(),
            fp=None,
        )

    monkeypatch.setattr("app.llm.request.urlopen", reject_request)
    client = GeminiLLMClient(Settings(google_api_key="test-key"))
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=1
    )

    try:
        client.generate(chunk, count=1)
    except LLMProviderError as error:
        assert error.status_code == 429
        assert "quota" in str(error).lower()
    else:
        raise AssertionError("A quota failure should be classified.")


def test_provider_accepts_json_fenced_in_markdown(
    monkeypatch: MonkeyPatch,
) -> None:
    client = GeminiLLMClient(Settings(google_api_key="test-key"))
    monkeypatch.setattr(
        client,
        "_request",
        lambda prompt, mime_type="text/plain": (
            '```json\n{"problems":[{"question":"Solve x + y = 2",'
            '"solution":"x=1, y=1","explanation":"Use substitution."}]}\n```'
        ),
    )
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=1
    )

    assert client.generate(chunk, count=1) == [
        ("Solve x + y = 2", "x=1, y=1", "Use substitution.")
    ]


def test_provider_prompt_requires_original_problems(
    monkeypatch: MonkeyPatch,
) -> None:
    client = GeminiLLMClient(Settings(google_api_key="test-key"))
    prompts: list[str] = []
    monkeypatch.setattr(
        client,
        "_request",
        lambda prompt, mime_type="text/plain": (
            prompts.append(prompt)
            or '{"problems":[{"question":"Solve x + y = 2",'
            '"solution":"x=1, y=1","explanation":"Use substitution."}]}'
        ),
    )
    chunk = ExerciseVectorStore().search(
        "Linear Equations in Two Variables", exercise_id=5
    )

    client.generate(chunk, count=1)

    assert "Create original problems" in prompts[0]
    assert "Do not copy, paraphrase, or reproduce" in prompts[0]
