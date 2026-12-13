"""Spec 3 §4.2 (API) and §6 (AI output) schemas. Every AI output model declares one example (Spec 0)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal["design", "walkthrough", "tradeoff", "failure"]
Classification = Literal["specific", "vague", "wrong", "no_answer", "skipped"]


# ------------------------------------------------------------------ AI output (§6.2–6.4)

class KeyPoint(BaseModel):
    id: str
    text: str = Field(max_length=140)
    weight: int = 1
    open: bool = False          # D30 — set only by deterministic fallbacks


class PlannedQuestion(BaseModel):
    category: Category
    source_id: str
    text: str = Field(max_length=260)
    key_points: list[KeyPoint] = Field(min_length=2, max_length=4)
    hint: str = Field(max_length=200)


class QuestionPlan(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"questions": [{
        "category": "design", "source_id": "P01",
        "text": "Why does assign_token lock the counter row instead of using a Redis counter?",
        "key_points": [{"id": "k1", "text": "SELECT FOR UPDATE serialises concurrent token assignment", "weight": 1},
                       {"id": "k2", "text": "Keeps tokens consistent with orders in one transaction", "weight": 1}],
        "hint": "Look at how the last token is read in assign_token."}]}]})
    questions: list[PlannedQuestion] = Field(min_length=1, max_length=10)


class QuickQuestion(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"question": {
        "category": "walkthrough", "source_id": "P01", "text": "Walk me through what assign_token does.",
        "key_points": [{"id": "k1", "text": "Reads the last token for the counter", "weight": 1},
                       {"id": "k2", "text": "Increments it inside a locked transaction", "weight": 1}],
        "hint": "Follow the query from top to bottom."}}]})
    question: PlannedQuestion


class PointJudgement(BaseModel):
    key_point_id: str
    covered: bool
    quote: str | None = None


class Assessment(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "classification": "specific",
        "points": [{"key_point_id": "k1", "covered": True, "quote": "we lock the counter row with select for update"}],
        "follow_up_question": None, "feedback": "Clear explanation of the row lock and why it prevents duplicates."}]})
    classification: Literal["specific", "vague", "wrong", "no_answer"]
    points: list[PointJudgement]
    follow_up_question: str | None = Field(None, max_length=220)
    feedback: str = Field(max_length=220)


# ------------------------------------------------------------------ API I/O (§4.2)

class RepoPreviewOut(BaseModel):
    owner: str
    name: str
    description: str | None = None
    stars: int | None = None
    default_branch: str
    languages: dict[str, int]


class CreateVivaIn(BaseModel):
    repo_url: str
    github_username: str | None = Field(None, max_length=39)
    report_document_id: str
    mode: Literal["exam", "practice"] = "exam"
    language: Literal["en", "hinglish"] = "en"      # S3: answers in code-mixed Hindi-English


class QuickVivaIn(BaseModel):
    repo_url: str


class RetakeIn(BaseModel):
    mode: Literal["exam", "practice"] = "practice"


class JobStarted(BaseModel):
    viva_id: str
    job_id: str


class SourceOut(BaseModel):
    kind: Literal["code", "report"]
    path: str | None = None
    start: int | None = None
    end: int | None = None
    page: int | None = None
    label: str


class KeyPointOut(BaseModel):
    id: str
    text: str


class QuestionOut(BaseModel):
    id: str
    ordinal: int
    is_follow_up: bool
    category: Category
    text: str
    audio_url: str | None
    source: SourceOut
    hint: str | None = None
    hint_code: str | None = None
    hint_language: str | None = None
    clock_seconds_left: int
    key_points: list[KeyPointOut] | None = None      # D28: demo mode / completed only


class CoveredOut(BaseModel):
    key_point_id: str
    text: str
    covered: bool
    quote: str | None = None


class AssessmentOut(BaseModel):
    classification: Classification
    transcript: str
    covered: list[CoveredOut]
    score: int
    will_follow_up: bool
    feedback: str | None = None


class StartOut(BaseModel):
    clock_seconds_left: int
    question: QuestionOut


class NextOut(BaseModel):
    next: QuestionOut | None
    clock_seconds_left: int


class AnswerTextIn(BaseModel):
    text: str = Field(max_length=4000)


class OverrideIn(BaseModel):
    score: int | None = Field(None, ge=0, le=4)       # None clears the adjustment
    note: str = Field("", max_length=500)


class TickIn(BaseModel):
    seconds_used: int = 0


class TickOut(BaseModel):
    clock_seconds_left: int


class VivaSummary(BaseModel):
    id: str
    code: str
    mode: str
    language: str = "en"
    status: str
    repo_url: str
    owner: str | None
    name: str | None
    student_name: str
    total_score: int | None
    band: str | None
    is_quick: bool
    created_at: str


class SnapshotOut(BaseModel):
    files_read: int
    bytes_read: int
    languages: dict[str, int]
    commit_count: int | None
    contributors: list[dict]
    commit_sha: str
    default_branch: str
    description: str | None
    files: list[str]
    student_share: float | None = None


class ReportInfoOut(BaseModel):
    page_count: int | None
    sections: list[dict]
    filename: str


class VivaDetail(VivaSummary):
    snapshot: SnapshotOut | None
    report: ReportInfoOut | None
    questions: list[QuestionOut] | None
    question_count: int
    last_job_id: str | None
    error_message: str | None
    clock_seconds_left: int
    current_question: QuestionOut | None = None


class RevisionItem(BaseModel):
    title: str
    why: str
    url: str | None
    path: str | None
    start: int | None
    end: int | None
    label: str


class QuestionReport(BaseModel):
    id: str
    ordinal: int
    category: Category
    text: str
    source: SourceOut
    source_code: str | None = None          # the cited passage (report only exists for completed vivas)
    source_language: str | None = None
    status: str
    answer_audio_url: str | None
    transcript: str | None
    typed: bool
    covered: list[CoveredOut]
    missed: list[CoveredOut]
    classification: str | None
    score: int | None
    feedback: str | None
    follow_up: "QuestionReport | None" = None
    mentioned: list[str] = []               # S4: identifiers from the cited code the student named
    mentioned_lines: list[int] = []
    override_note: str | None = None        # D68: set when an instructor adjusted this mark
    computed_score: int | None = None       # the examiner's mark before the instructor's adjustment


class ReportOut(BaseModel):
    viva: VivaSummary
    total_score: int
    band: str
    criterion_scores: dict[str, float | None]
    criterion_reasons: dict[str, str]
    questions: list[QuestionReport]
    revision_items: list[RevisionItem]
    duration_seconds: int
    repo: dict
    ownership_note: str | None = None        # S2: context for the examiner (shown to instructors)


# ------------------------------------------------------------------ cohort (stretch S1, S2, S5)

class CohortStats(BaseModel):
    completed: int
    median_score: float | None
    viva_ready_pct: float | None
    median_seconds: float | None


class CohortRow(BaseModel):
    viva_id: str
    code: str
    student_name: str
    repo: str
    total_score: int
    band: str
    criteria: dict[str, float | None]
    seconds: int
    completed_at: str
    commit_share: float | None
    ownership_note: str | None


class CohortGap(BaseModel):
    pattern: str
    key_point: str
    missed: int
    asked: int


class CohortOut(BaseModel):
    stats: CohortStats
    rows: list[CohortRow]
    gaps: list[CohortGap]
