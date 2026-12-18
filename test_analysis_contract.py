import unittest
from dataclasses import replace

from analysis_contract import AnalysisInput, AnalysisResult, Evidence, run_analysis, validate_result


ARTICLE = AnalysisInput("item1", "A launch", "🚀 Café introduces a new model.")
RESULT = AnalysisResult("fixture", "example", "1", "2.6.8.1", "C", "models", 50, 0.8,
                        "Café announced a model.", (Evidence(2, 6, "Café"),), entities=("Café",))


class FakeEngine:
    def __init__(self, network=False, result=RESULT):
        self.requires_network = network
        self.calls = []
        self.result = result

    def analyze(self, item):
        self.calls.append(item)
        return self.result


class ContractTests(unittest.TestCase):
    def test_offline_default(self):
        engine = FakeEngine()
        self.assertIs(run_analysis(ARTICLE, engine), RESULT)
        self.assertEqual(engine.calls, [ARTICLE])

    def test_network_opt_in_per_call(self):
        engine = FakeEngine(True)
        for flag in ("true", 1, False):
            with self.assertRaises(PermissionError):
                run_analysis(ARTICLE, engine, allow_network=flag)
        self.assertEqual(engine.calls, [])
        self.assertIs(run_analysis(ARTICLE, engine, allow_network=True), RESULT)
        with self.assertRaises(PermissionError):
            run_analysis(ARTICLE, engine)
        self.assertEqual(engine.calls, [ARTICLE])

    def test_undeclared_engine(self):
        engine = FakeEngine()
        del engine.requires_network
        with self.assertRaises(ValueError):
            run_analysis(ARTICLE, engine, allow_network=True)
        self.assertFalse(engine.calls)

    def test_no_title_only_analysis(self):
        with self.assertRaises(ValueError):
            replace(ARTICLE, text="  ")

    def test_body_offsets(self):
        for evidence in ((), (Evidence(0, 8, ARTICLE.title),), (Evidence(2, 6, "Cafe"),),
                         (Evidence(-1, 1, "🚀"),), (Evidence(0, 999, ARTICLE.text),),
                         (Evidence(1, 2, " "),), (Evidence(False, 1, "🚀"),)):
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                run_analysis(ARTICLE, FakeEngine(result=replace(RESULT, evidence=evidence)))

    def test_metadata_and_ranges(self):
        for name, values in {
            "method": [None], "provider": [" "], "version": [""], "pipeline_version": [1],
            "topic": ["unknown"], "classification": ["E"], "summary": [""], "entities": [("",)],
            "significance": [-1, 101, True], "confidence": [float("nan"), float("inf"), 1.1],
            "cost_microusd": [-1, 1.5, 2**63], "elapsed_ms": [False, -10],
        }.items():
            for value in values:
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    validate_result(ARTICLE, replace(RESULT, **{name: value}))
        for n in (0, 1):
            validate_result(ARTICLE, replace(RESULT, significance=100*n, confidence=n))
