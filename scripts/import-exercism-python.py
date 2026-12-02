#!/usr/bin/env python3
"""Import the reviewed, practice-only Exercism Python pilot from a pinned local checkout.

Usage: python3 scripts/import-exercism-python.py UPSTREAM_CHECKOUT OUTPUT_JSON
No network requests, video downloads, grading secrets, or repository mutations.
Only introductions, instructions, starters, public examples and MIT notices are exported.
"""
import argparse
import ast
import json
import io
import re
import runpy
import subprocess
import tokenize
from pathlib import Path

REVISION = "479f11b44b02337b0413e805b948491c2179615a"
REPOSITORY = "https://github.com/exercism/python"
# Concise Solve prompts authored for the Playground; Learn retains upstream material.
SOLVE_SUMMARIES = {
    "hello-world": "Change `hello()` (no parameters) so that it returns the exact string `Hello, World!`.",
    "guidos-gorgeous-lasagna": "1. Set `EXPECTED_BAKE_TIME` to 40 minutes.\n2. `bake_time_remaining(elapsed_bake_time)`: return the minutes of baking still needed, given the time already in the oven.\n3. `preparation_time_in_minutes(number_of_layers)`: return the preparation time, using 2 minutes per layer.\n4. `elapsed_time_in_minutes(number_of_layers, elapsed_bake_time)`: return the total minutes spent preparing and baking so far.\n5. Add a docstring to each function.",
    "currency-exchange": "1. `exchange_money(budget, exchange_rate)`: return the foreign currency received for the starting budget; the exchange rate is domestic currency per unit of foreign currency.\n2. `get_change(budget, exchanging_value)`: return the budget left after exchanging the specified amount.\n3. `get_value_of_bills(denomination, number_of_bills)`: return the total value of the specified number of bills at that denomination, excluding fractions.\n4. `get_number_of_bills(amount, denomination)`: return the number of whole bills that fit within the amount.\n5. `get_leftover_of_bills(amount, denomination)`: return the amount left over after taking whole bills.\n6. `exchangeable_value(budget, exchange_rate, spread, denomination)`: increase the exchange rate by the percentage fee (`spread`), then return the maximum foreign currency value in whole bills as an integer.",
    "ghost-gobble-arcade-game": "Each parameter is a Boolean (`True` or `False`). Return a Boolean for each task.\n\n1. `eat_ghost(power_pellet_active, touching_ghost)`: return whether the player has an active power pellet and touches a ghost.\n2. `score(touching_power_pellet, touching_dot)`: return whether the player touches a power pellet or a dot.\n3. `lose(power_pellet_active, touching_ghost)`: return whether the player touches a ghost without an active power pellet.\n4. `win(has_eaten_all_dots, power_pellet_active, touching_ghost)`: return whether all dots have been eaten and the player has not lost.",
    "meltdown-mitigation": "1. `is_criticality_balanced(temperature, neutrons_emitted)`: return whether the three criticality conditions are met. Temperature is in kelvin; neutrons are emitted per second. Use the exact cutoffs in Learn.\n2. `reactor_efficiency(voltage, current, theoretical_max_power)`: return the efficiency band (`green`, `orange`, `red`, or `black`) for the measured voltage and current relative to theoretical maximum power. See Learn for the bands.\n3. `fail_safe(temperature, neutrons_produced_per_second, threshold)`: return `LOW`, `NORMAL` (within 10%, inclusive), or `DANGER` by comparing the combined reading with the given threshold.",
    "black-jack": "Cards are strings. Face cards are worth 10 points; aces start at 1 point unless the task asks otherwise.\n\n1. `value_of_card(card)`: return the numerical value of the given card.\n2. `higher_card(card_one, card_two)`: return the higher-value card, or both cards as a tuple in input order if tied.\n3. `value_of_ace(card_one, card_two)`: choose 1 or 11 for an additional ace without going over 21; use 1 if an ace is already present.\n4. `is_blackjack(card_one, card_two)`: return whether the two cards are an ace and a ten-value card.\n5. `can_split_pairs(card_one, card_two)`: return whether the cards have equal value.\n6. `can_double_down(card_one, card_two)`: return whether the starting total is 9, 10, or 11.",
    "little-sisters-vocab": "1. `add_prefix_un(word)`: add `un` to the beginning of the given word.\n2. `make_word_groups(vocab_words)`: the first list item is the prefix. Apply it to all remaining words, returning the prefix and prefixed words separated by ` :: `.\n3. `remove_suffix_ness(word)`: remove the given word's `ness` suffix, restoring a final `i` to `y` where required.\n4. `adjective_to_verb(sentence, index)`: extract the word at the specified index in the sentence and add `en`.",
    "card-games": "1. `get_rounds(number)`: return a list of the given round number and the next two rounds.\n2. `concatenate_rounds(rounds_1, rounds_2)`: combine the two lists in order.\n3. `list_contains_round(rounds, number)`: return whether the specified round number is in the list.\n4. `card_average(hand)`: return the average value of the list of cards.\n5. `approx_average_is_average(hand)`: return whether either the average of the first and last card or the middle card equals the true average. The hand has an odd number of cards.\n6. `average_even_is_average_odd(hand)`: return whether the average at even indexes equals the average at odd indexes.\n7. `maybe_double_last(hand)`: double the last card if it is a Jack (11), then return the hand."
}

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


def starter_folds(starter):
    """Zero-based inclusive line ranges for documentation, never executable code."""
    tree = ast.parse(starter)
    ranges = []
    lines = starter.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and ast.get_docstring(node, clean=False) is not None:
            doc = node.body[0]
            if (doc.lineno < doc.end_lineno
                    and not lines[doc.lineno - 1].encode()[:doc.col_offset].strip()
                    and not lines[doc.end_lineno - 1].encode()[doc.end_col_offset:].strip()):
                ranges.append({"start": doc.lineno - 1, "end": doc.end_lineno - 1})
    comments = []
    for token in tokenize.generate_tokens(io.StringIO(starter).readline):
        if token.type == tokenize.COMMENT and not token.line[:token.start[1]].strip():
            # Keep actionable TODO lines visible, even when followed by commentary.
            if not re.match(r"#\s*TODO\b", token.string, flags=re.I):
                comments.append(token.start[0] - 1)
    run = []
    for line in comments + [-2]:
        if run and line != run[-1] + 1:
            if len(run) > 1:
                ranges.append({"start": run[0], "end": run[-1]})
            run = []
        run.append(line)
    return sorted(ranges, key=lambda item: item["start"])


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
            "starterFolds": starter_folds(starter),
            "solve": SOLVE_SUMMARIES[slug],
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
