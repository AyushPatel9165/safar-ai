import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.agent import run_agent  # noqa: E402

PROMPTS_PATH = Path(__file__).resolve().parent / "test_prompts.json"


def _extract_tool_args(messages: list[dict[str, Any]], tool_name: str) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    for msg in messages:
        for call in msg.get("tool_calls") or []:
            fn = call.get("function") or {}
            if fn.get("name") == tool_name:
                try:
                    parsed = json.loads(fn.get("arguments") or "{}")
                    if isinstance(parsed, dict):
                        collected.append(parsed)
                except json.JSONDecodeError:
                    continue
    return collected


def _args_match(expected_args: dict[str, Any], actual_calls: list[dict[str, Any]]) -> bool:
    if not expected_args:
        return True
    for call_args in actual_calls:
        matched = True
        for key, expected_val in expected_args.items():
            actual_val = call_args.get(key)
            if actual_val is None:
                matched = False
                break
            if isinstance(expected_val, str) and isinstance(actual_val, str):
                if expected_val.casefold() != actual_val.strip().casefold():
                    matched = False
                    break
            elif actual_val != expected_val:
                matched = False
                break
        if matched:
            return True
    return False


def _parse_only(only_arg: str | None) -> set[int] | None:
    if not only_arg:
        return None
    selected: set[int] = set()
    for part in only_arg.split(","):
        part = part.strip()
        if part.isdigit():
            selected.add(int(part))
    return selected


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Safar AI evals.")
    parser.add_argument(
        "--only",
        type=str,
        default=None,
        help="Comma-separated prompt numbers to run, e.g. --only 3,5,21",
    )
    args = parser.parse_args()
    only_indices = _parse_only(args.only)

    cases = json.loads(PROMPTS_PATH.read_text(encoding="utf-8"))
    selected_cases = [
        (idx, case)
        for idx, case in enumerate(cases, start=1)
        if only_indices is None or idx in only_indices
    ]

    results: list[dict[str, Any]] = []
    consecutive_rate_limits = 0
    quota_stopped = False

    for pos, (index, case) in enumerate(selected_cases):
        prompt = case["prompt"]
        expected_tool = case["expected_tool"]
        expected_args = case.get("expected_args") or {}

        answer, messages, tools_used = run_agent([{"role": "user", "content": prompt}])
        is_rate_limit = (
            "429" in answer
            or "Too many requests" in answer
            or "Abhi requests zyada hain" in answer
        )

        if is_rate_limit:
            consecutive_rate_limits += 1
            results.append(
                {
                    "index": index,
                    "prompt": prompt,
                    "expected": expected_tool,
                    "actual": ", ".join(tools_used) if tools_used else "none",
                    "status": "SKIPPED (rate limit)",
                }
            )
            if consecutive_rate_limits >= 3:
                quota_stopped = True
                break
        else:
            consecutive_rate_limits = 0
            if expected_tool == "none":
                tool_ok = len(tools_used) == 0
                args_ok = True
            else:
                tool_ok = expected_tool in tools_used
                actual_calls = _extract_tool_args(messages, expected_tool)
                args_ok = tool_ok and _args_match(expected_args, actual_calls)

            status = "PASS" if (tool_ok and args_ok) else "FAIL"
            results.append(
                {
                    "index": index,
                    "prompt": prompt,
                    "expected": expected_tool,
                    "actual": ", ".join(tools_used) if tools_used else "none",
                    "status": status,
                }
            )

        if pos < len(selected_cases) - 1:
            time.sleep(4)

    executed = sum(1 for item in results if item["status"] in {"PASS", "FAIL"})
    skipped = sum(1 for item in results if item["status"].startswith("SKIPPED"))
    passed_count = sum(1 for item in results if item["status"] == "PASS")
    accuracy = (passed_count / executed * 100) if executed else 0.0

    print(f"{'#':<3} {'Status':<20} {'Expected':<15} {'Actual':<22} {'Prompt'}")
    print("-" * 100)
    for item in results:
        prompt_preview = item["prompt"][:34] + ("..." if len(item["prompt"]) > 34 else "")
        print(
            f"{item['index']:<3} {item['status']:<20} {item['expected']:<15} {item['actual'][:22]:<22} {prompt_preview}"
        )
    print("-" * 100)
    print(
        f"Executed: {executed} | Skipped: {skipped} | Passed: {passed_count}/{executed} | Accuracy: {accuracy:.1f}%"
    )
    if quota_stopped:
        print("Quota khatam, baad me dobara chalao")


if __name__ == "__main__":
    main()
