#!/usr/bin/env python3
"""Import the reviewed, practice-only Exercism Python pilot from a pinned local checkout.

Usage: python3 scripts/import-exercism-python.py UPSTREAM_CHECKOUT OUTPUT_JSON
No network requests, video downloads, grading secrets, or repository mutations.
Only introductions, instructions, starters, public examples and MIT notices are exported.
"""
import argparse
import ast
import json
import re
import runpy
import subprocess
from pathlib import Path

REVISION = "479f11b44b02337b0413e805b948491c2179615a"
REPOSITORY = "https://github.com/exercism/python"
# Curated public examples use the existing Playground Python literal-return contract.
# Each required function is represented; this is not the full upstream test suite.
PILOT = [
    ("hello-world", "hello_world", "practice", [
        ("hello()", "'Hello, World!'"),
    ]),
    ("guidos-gorgeous-lasagna", "lasagna", "concept", [
        ("bake_time_remaining(30)", "10"),
        ("bake_time_remaining(1)", "39"),
        ("EXPECTED_BAKE_TIME", "40"),
        ("preparation_time_in_minutes(2)", "4"),
        ("elapsed_time_in_minutes(3, 20)", "26"),
        ("bool(bake_time_remaining.__doc__)", "True"),
        ("bool(preparation_time_in_minutes.__doc__)", "True"),
        ("bool(elapsed_time_in_minutes.__doc__)", "True"),
    ]),
    ("currency-exchange", "exchange", "concept", [
        ("exchange_money(127.5, 1.2)", "106.25"),
        ("get_change(127.5, 120)", "7.5"),
        ("get_value_of_bills(5, 128)", "640"),
        ("get_number_of_bills(127.5, 5)", "25"),
        ("get_leftover_of_bills(127.5, 20)", "7.5"),
        ("exchangeable_value(127.25, 1.20, 10, 20)", "80"),
        ("exchangeable_value(127.25, 1.20, 10, 5)", "95"),
    ]),
    ("ghost-gobble-arcade-game", "arcade_game", "concept", [
        ("eat_ghost(False, True)", "False"),
        ("eat_ghost(True, True)", "True"),
        ("score(False, True)", "True"),
        ("score(False, False)", "False"),
        ("lose(False, True)", "True"),
        ("lose(True, True)", "False"),
        ("win(False, True, False)", "False"),
        ("win(True, False, False)", "True"),
    ]),
    ("meltdown-mitigation", "conditionals", "concept", [
        ("is_criticality_balanced(750, 600)", "True"),
        ("is_criticality_balanced(800, 500)", "False"),
        ("reactor_efficiency(200, 50, 15000)", "'orange'"),
        ("reactor_efficiency(10, 800, 10000)", "'green'"),
        ("reactor_efficiency(10, 299, 10000)", "'black'"),
        ("fail_safe(1000, 30, 5000)", "'DANGER'"),
        ("fail_safe(100, 10, 5000)", "'LOW'"),
        ("fail_safe(500, 10, 5000)", "'NORMAL'"),
    ]),
    ("black-jack", "black_jack", "concept", [
        ("value_of_card('K')", "10"),
        ("value_of_card('A')", "1"),
        ("higher_card('K', '10')", "('K', '10')"),
        ("higher_card('4', '6')", "'6'"),
        ("value_of_ace('7', '3')", "11"),
        ("value_of_ace('6', 'K')", "1"),
        ("is_blackjack('A', 'K')", "True"),
        ("is_blackjack('10', '9')", "False"),
        ("can_split_pairs('Q', 'K')", "True"),
        ("can_split_pairs('10', 'A')", "False"),
        ("can_double_down('A', '9')", "True"),
        ("can_double_down('10', '2')", "False"),
    ]),
    ("little-sisters-vocab", "strings", "concept", [
        ("add_prefix_un('happy')", "'unhappy'"),
        ("make_word_groups(['en', 'close', 'joy', 'lighten'])", "'en :: enclose :: enjoy :: enlighten'"),
        ("remove_suffix_ness('heaviness')", "'heavy'"),
        ("remove_suffix_ness('sadness')", "'sad'"),
        ("adjective_to_verb('It got dark as the sun set.', 2)", "'darken'"),
        ("adjective_to_verb('I need to make that bright.', -1)", "'brighten'"),
    ]),
    ("card-games", "lists", "concept", [
        ("get_rounds(27)", "[27, 28, 29]"),
        ("concatenate_rounds([27, 28, 29], [35, 36])", "[27, 28, 29, 35, 36]"),
        ("list_contains_round([27, 28, 29, 35, 36], 29)", "True"),
        ("list_contains_round([27, 28, 29, 35, 36], 30)", "False"),
        ("card_average([5, 6, 7])", "6.0"),
        ("approx_average_is_average([1, 2, 3])", "True"),
        ("approx_average_is_average([1, 2, 3, 5, 9])", "False"),
        ("average_even_is_average_odd([1, 2, 3])", "True"),
        ("average_even_is_average_odd([1, 2, 3, 4])", "False"),
        ("maybe_double_last([5, 9, 11])", "[5, 9, 22]"),
        ("maybe_double_last([5, 9, 10])", "[5, 9, 10]"),
    ]),
]


def normalize_markdown(text):
    # Exercism's custom callout fences are not standard Markdown.
    text = re.sub(r"(?ms)^~~~~exercism/[^\n]*\n(.*?)^~~~~\s*$", r"\1", text)
    # Never embed third-party images or videos; the original lesson remains linked.
    text = re.sub(r"!\[([^\]]*)\]\([^\n)]*\)", r"\1", text)
    text = re.sub(r"!\[([^\]]*)\]\[[^\]]*\]", r"\1", text)
    text = re.sub(r"(?is)<(?:img|iframe|video)\b[^>]*>(?:.*?</(?:iframe|video)>)?", "", text)
    return text.strip()


def import_pilot(upstream):
    actual = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if actual != REVISION:
        raise ValueError(f"Expected reviewed Exercism revision {REVISION}, got {actual}")
    if subprocess.check_output(["git", "-C", str(upstream), "status", "--porcelain"], text=True).strip():
        raise ValueError("Exercism checkout must be clean")
    config = json.loads((upstream / "config.json").read_text())
    license_text = (upstream / "LICENSE").read_text()
    if "MIT License" not in license_text or "Copyright (c) 2021 Exercism" not in license_text:
        raise ValueError("Unexpected upstream license")
    rows = []
    for slug, stem, kind, cases in PILOT:
        metadata = next(x for x in config["exercises"][kind] if x["slug"] == slug)
        root = upstream / "exercises" / kind / slug
        starter = (root / (stem + ".py")).read_text()
        ast.parse(starter)
        instructions = normalize_markdown((root / ".docs/instructions.md").read_text())
        if slug == "hello-world":
            instructions = instructions.replace(
                "- Submit your solution and check it at the website.",
                "- Use Check in the Playground to compare your result with the public example. This pilot does not award grades."
            )
        introduction = normalize_markdown((root / ".docs/introduction.md").read_text()) if kind == "concept" else (
            "A Python function can return a value to its caller. Use the `return` keyword for the result; printing it is not the same."
        )
        # Verify our reviewed public examples with the pinned upstream reference implementation.
        # The reference code and upstream test suite are never copied to the generated catalog.
        reference = root / ".meta" / ("exemplar.py" if kind == "concept" else "example.py")
        env = runpy.run_path(str(reference))
        for call, expected in cases:
            value = eval(compile(ast.parse(call, mode="eval"), "public-example", "eval"), env)
            literal = ast.literal_eval(expected)
            if type(value) is not type(literal) or value != literal:
                raise ValueError(f"{slug}: {call} expected {expected}, got {value!r}")
        url = f"https://exercism.org/tracks/python/exercises/{slug}"
        skills = metadata.get("concepts", metadata.get("practices", [])) or ["basics"]
        rows.append({
            "id": "exercism-python-" + slug,
            "title": metadata["name"],
            "kind": "lesson" if kind == "concept" else "challenge",
            "practiceOnly": True,
            "points": 0,
            "difficulty": "Very Easy" if slug == "hello-world" else "Easy",
            "language": "python",
            "languages": ["python"],
            "mode": "function",
            "starter": starter,
            "cases": [{"call": call, "expected": expected} for call, expected in cases],
            "instructions": instructions,
            "introduction": introduction,
            "skills": skills,
            "prerequisites": metadata.get("prerequisites", []),
            "source": {"provider": "Exercism", "id": slug, "uuid": metadata["uuid"],
                       "url": url, "repository": REPOSITORY, "revision": REVISION,
                       "license": "MIT", "licenseText": license_text},
            "learningResources": [{"title": "Original Exercism activity", "provider": "Exercism",
                                   "type": "external_lesson", "url": url}],
        })
    if len(rows) != 8 or len({r["id"] for r in rows}) != 8:
        raise ValueError("Pilot must contain eight distinct activity IDs")
    return {"schemaVersion": 1, "activities": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pilot = import_pilot(args.upstream)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pilot, indent=2, ensure_ascii=False) + "\n")
    print(f"Verified {len(pilot['activities'])} pilot activities / "
          f"{sum(len(a['cases']) for a in pilot['activities'])} public examples against pinned references.")


if __name__ == "__main__":
    main()
