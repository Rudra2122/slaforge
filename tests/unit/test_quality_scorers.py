import json

from benchmarks.quality.evaluate import (paired_bootstrap, rouge_l, score, score_code, score_json, score_math,
                                         score_qa)


def test_qa_alias_and_word_boundary():
    assert score_qa("The answer is Au.", ["au"]) == 1.0
    assert score_qa("Paul", ["au"]) == 0.0            # no substring false positives
    assert score_qa("seven continents", ["7", "seven"]) == 1.0


def test_rouge_l():
    assert rouge_l("the cat sat on the mat", "the cat sat on the mat") == 1.0
    assert 0 < rouge_l("the cat sat", "the cat sat on the mat") < 1
    assert rouge_l("", "x") == 0.0


def test_json_scoring_types_and_values():
    exp = {"name": "Alice", "age": 30}
    assert score_json('Sure: {"name": "Alice", "age": 30}', exp) == 1.0
    assert score_json('{"name": "Alice", "age": "30"}', exp) == 0.0     # wrong type
    assert score_json('{"name": "Bob", "age": 30}', exp) == 0.0
    assert score_json("not json", exp) == 0.0


def test_code_is_executed_against_tests():
    tests = ["assert add(2, 3) == 5"]
    assert score_code("```python\ndef add(a, b):\n    return a + b\n```", tests) == 1.0
    assert score_code("def add(a, b):\n    return a - b", tests) == 0.0
    assert score_code("while True:\n    pass", tests, timeout_s=1) == 0.0     # timeout -> fail
    assert score_code("import sys; sys.exit(0)\ndef add(a,b): return a+b", tests) == 0.0  # must reach ALL_PASSED


def test_math_extracts_final_answer():
    assert score_math("4*3=12, 20-12=8. Answer: 8", 8) == 1.0
    assert score_math("I think 7", 8) == 0.0


def test_suite_is_well_formed_and_reference_answers_score_perfectly():
    suite = json.load(open("benchmarks/quality/suite_v1.json"))
    assert len(suite["items"]) == 50
    for it in suite["items"]:
        gold = {"qa": lambda i: i["answers"][0], "summarization": lambda i: i["reference"],
                "structured": lambda i: json.dumps(i["expected"]), "reasoning": lambda i: f"Answer: {i['answer']}",
                "code": None}[it["family"]]
        if gold:
            assert score(it, gold(it)) == 1.0, it["id"]


def test_paired_bootstrap_ci():
    a = [0.0] * 40 + [1.0] * 10
    b = [1.0] * 40 + [1.0] * 10
    d, lo, hi = paired_bootstrap(a, b)
    assert d == 0.8 and lo > 0.6
    d, lo, hi = paired_bootstrap([1, 0] * 25, [0, 1] * 25)
    assert lo < 0 < hi
