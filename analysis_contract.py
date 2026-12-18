"""Contract for trusted article analyzers. No provider is loaded or called on import."""
from dataclasses import dataclass
from typing import Protocol


TOPICS = frozenset({"security", "ediscovery", "models", "legislation", "leadership", "news", "other"})
CLASSIFICATIONS = frozenset("ABCDF")


def _required(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")


@dataclass(frozen=True)
class AnalysisInput:
    item_id: str
    title: str
    text: str
    publisher: str = ""
    url: str = ""

    def __post_init__(self):
        for name in ("item_id", "title", "text"):
            _required(name, getattr(self, name))
        if not isinstance(self.publisher, str) or not isinstance(self.url, str):
            raise ValueError("publisher and url must be strings")


@dataclass(frozen=True)
class Evidence:
    """Zero-based Python slice of AnalysisInput.text. The quote is for validation only."""
    start: int
    end: int
    quote: str


@dataclass(frozen=True)
class AnalysisResult:
    method: str
    provider: str
    version: str
    pipeline_version: str
    classification: str
    topic: str
    significance: float
    confidence: float
    summary: str
    evidence: tuple[Evidence, ...]
    elapsed_ms: int = 0
    cost_microusd: int = 0
    entities: tuple[str, ...] = ()


class AnalysisEngine(Protocol):
    """Adapters must defer all network access until analyze and declare it here."""
    requires_network: bool

    def analyze(self, item: AnalysisInput) -> AnalysisResult: ...


def validate_result(item: AnalysisInput, result: AnalysisResult) -> AnalysisResult:
    if not isinstance(item, AnalysisInput) or not isinstance(result, AnalysisResult):
        raise ValueError("expected AnalysisInput and AnalysisResult")
    for name in ("method", "provider", "version", "pipeline_version",
                 "classification", "topic", "summary"):
        _required(name, getattr(result, name))
    if result.topic not in TOPICS or result.classification not in CLASSIFICATIONS:
        raise ValueError("unknown topic or classification")
    for name, maximum in (("significance", 100), ("confidence", 1)):
        value = getattr(result, name)
        if type(value) not in (int, float) or not 0 <= value <= maximum:
            raise ValueError(f"{name} must be in [0, {maximum}]")
    for name in ("elapsed_ms", "cost_microusd"):
        value = getattr(result, name)
        if type(value) is not int or not 0 <= value < 2**63:
            raise ValueError(f"{name} must be a nonnegative signed 64-bit integer")
    if not isinstance(result.entities, tuple):
        raise ValueError("entities must be a tuple")
    for entity in result.entities:
        _required("entity", entity)
    if not isinstance(result.evidence, tuple) or not result.evidence:
        raise ValueError("expected a nonempty tuple of evidence")
    offsets = set()
    for span in result.evidence:
        if (not isinstance(span, Evidence) or type(span.start) is not int
                or type(span.end) is not int or not 0 <= span.start < span.end <= len(item.text)):
            raise ValueError("invalid evidence span")
        if (span.start, span.end) in offsets:
            raise ValueError("duplicate evidence span")
        offsets.add((span.start, span.end))
        _required("quote", span.quote)
        if item.text[span.start:span.end] != span.quote:
            raise ValueError("evidence does not match article text")
    return result


def run_analysis(item: AnalysisInput, engine: AnalysisEngine, *,
                 allow_network: bool = False) -> AnalysisResult:
    """Default to offline engines only. This gate relies on truthful adapter declarations."""
    if not isinstance(item, AnalysisInput):
        raise ValueError("expected AnalysisInput")
    network = getattr(engine, "requires_network", None)
    if type(network) is not bool:
        raise ValueError("engine must declare requires_network as a boolean")
    if network and allow_network is not True:
        raise PermissionError("network analysis requires explicit opt-in")
    return validate_result(item, engine.analyze(item))
