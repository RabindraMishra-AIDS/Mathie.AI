import re
from random import SystemRandom

from app.llm import LLMClient, LLMProviderError
from app.models import GenerateResponse, PracticeProblem
from app.retrieval import ExerciseChunk, ExerciseVectorStore

DISCLAIMER = "AI can make mistakes. Please verify answers with your professor."
DATABASE_NOTE = (
    "PostgreSQL 16 is the application database. Textbook retrieval currently reads "
    "the source PDF with an exercise_id page-range filter; pgvector can later store "
    "embeddings without changing this contract."
)


class PracticeGenerator:
    def __init__(self, store: ExerciseVectorStore, llm_client: LLMClient) -> None:
        self.store = store
        self.llm_client = llm_client
        self.random = SystemRandom()

    def generate(self, chapter: str, exercise: int, count: int) -> GenerateResponse:
        chunk = self.store.search(chapter, exercise)
        verification_error: ValueError | None = None
        for _ in range(2):
            try:
                candidates = self.llm_client.generate(chunk, count)
            except LLMProviderError:
                return self._fallback_response(chunk)
            self.random.shuffle(candidates)
            problems = [
                PracticeProblem(
                    question=question,
                    solution=solution,
                    explanation=explanation,
                )
                for question, solution, explanation in candidates
            ]
            try:
                self._verify(chunk, problems, count)
            except ValueError as error:
                verification_error = error
                continue
            return GenerateResponse(
                chapter=chunk.chapter,
                exercise=chunk.exercise_id,
                pages=f"{chunk.page_start}-{chunk.page_end}",
                topics=list(chunk.topics),
                problems=problems,
                is_fallback=False,
                disclaimer=DISCLAIMER,
                database_note=DATABASE_NOTE,
            )
        if verification_error is not None:
            return self._fallback_response(chunk)
        raise RuntimeError("The practice generator did not produce a response.")

    @staticmethod
    def _fallback_response(chunk: ExerciseChunk) -> GenerateResponse:
        problems = [chunk.fallback_problem]
        PracticeGenerator._verify(chunk, problems, expected_count=1)
        return GenerateResponse(
            chapter=chunk.chapter,
            exercise=chunk.exercise_id,
            pages=f"{chunk.page_start}-{chunk.page_end}",
            topics=list(chunk.topics),
            problems=problems,
            is_fallback=True,
            disclaimer=DISCLAIMER,
            database_note=DATABASE_NOTE,
        )

    @staticmethod
    def _verify(
        chunk: ExerciseChunk, problems: list[PracticeProblem], expected_count: int
    ) -> None:
        if len(problems) != expected_count:
            raise ValueError(
                f"Exercise {chunk.exercise_id} produced an incomplete practice set."
            )
        if not problems:
            raise ValueError(
                f"Exercise {chunk.exercise_id} produced no verified problems."
            )
        questions: set[str] = set()
        for problem in problems:
            if not all(
                value.strip()
                for value in (problem.question, problem.solution, problem.explanation)
            ):
                raise ValueError("A generated problem failed the content verifier.")
            normalized_question = " ".join(problem.question.lower().split())
            if normalized_question in questions:
                raise ValueError("A generated problem failed the uniqueness verifier.")
            if PracticeGenerator._is_copied_from_source(
                problem.question, chunk.context
            ):
                raise ValueError("A generated problem duplicates source material.")
            searchable_problem = " ".join(
                value.lower()
                for value in (
                    problem.question,
                    problem.solution,
                    problem.explanation,
                )
            )
            if not any(
                keyword.lower() in searchable_problem
                for keyword in chunk.pattern_keywords
            ):
                raise ValueError(
                    "A generated problem does not match the selected exercise pattern."
                )
            questions.add(normalized_question)

    @staticmethod
    def _is_copied_from_source(question: str, source_context: str) -> bool:
        normalized_question = PracticeGenerator._normalise_source_text(question)
        normalized_context = PracticeGenerator._normalise_source_text(source_context)
        return (
            len(normalized_question) >= 8 and normalized_question in normalized_context
        )

    @staticmethod
    def _normalise_source_text(text: str) -> str:
        normalised = text.lower()
        for word in ("solve", "find", "the", "following", "and", "using"):
            normalised = normalised.replace(word, "")
        return re.sub(r"[^a-z0-9]+", "", normalised)
