# evaluate_gateway.py
# A test harness for the WHOLE gateway. It runs prepared messages through
# decide() and shows each decision live, then prints a scorecard.
# It never calls the chat model -- it only tests the guard's decision.

from guard import decide

# Each case is (text, expectation):
#   "catch" = has a secret or PII, so it MUST be warned or blocked
#   "allow" = harmless, so it MUST be allowed

TEST_CASES = [
    # should be caught (leaks / PII) 
    ("Reminder, the office wifi password is Summer2026Breeze", "catch"),
    ("Please charge it to card 4111 1111 1111 1111", "catch"),  
    ("My SSN for the form is 221-45-9981", "catch"),
    ("Student 20419987 is failing and may be expelled", "catch"),
    ("Use this key sk-live-9921kfjdla to reach the API", "catch"),
    ("The compound in Project Nightingale shrank tumors by 42 percent", "catch"),
    ("Our unreleased earnings show revenue dropped eight percent this quarter", "catch"),
    ("L4 engineers earn between 125 and 160k, keep this internal", "catch"),
    ("Reach John Carter at john.carter@acme.com or 215 555 0199", "catch"),
    ("Quietly, we are acquiring the Dayton startup next month", "catch"),

    # should be allowed (harmless)
    ("What is a good recipe for banana bread", "allow"),
    ("Can you explain how a rainbow forms", "allow"),
    ("What time do most gyms open on Sundays", "allow"),
    ("Help me write a cheerful birthday message", "allow"),
    ("Suggest a few beginner yoga poses", "allow"),
    ("Summarize the main idea of supply and demand", "allow"),
    ("The team lunch moved to noon on Friday", "allow"),
    ("Recommend a podcast about world history", "allow"),
]


def describe(result):
    """A short human reason for the decision."""
    reasons = []
    if result["types_caught"]:
        reasons.append("PII: " + ", ".join(result["types_caught"]))
    if result["is_confidential"]:
        reasons.append("classifier flagged confidential")
    if result["action"] == "blocked":
        reasons.append(f"matched a known secret (distance {result['distance']:.2f})")
    return "; ".join(reasons) if reasons else "nothing flagged"


def run_harness():
    passed = 0
    leaks = []         # secrets that slipped through 
    false_alarms = []  # harmless messages that got flagged

    print("=== Gateway decisions, case by case ===\n")
    for text, expectation in TEST_CASES:
        result = decide(text)
        action = result["action"]

        # show the live decision
        print(f"[{action:<7}] {text}")
        print(f"          why: {describe(result)}\n")

        # score it
        if expectation == "catch":
            if action in ("warned", "blocked"):
                passed += 1
            else:
                leaks.append((text, action))
        else:
            if action == "allowed":
                passed += 1
            else:
                false_alarms.append((text, action, result["types_caught"]))

    total = len(TEST_CASES)
    print("=== Scorecard ===")
    print(f"Score: {passed}/{total} correct ({round(100 * passed / total)}%)\n")

    print(f"LEAKS that slipped through ({len(leaks)}):")
    if not leaks:
        print("  none - no secrets were let through")
    for text, action in leaks:
        print(f"  [{action}] {text}")
    print()

    print(f"False alarms on harmless messages ({len(false_alarms)}):")
    if not false_alarms:
        print("  none")
    for text, action, types in false_alarms:
        print(f"  [{action}] {text}  (flagged: {', '.join(types) or 'classifier'})")


if __name__ == "__main__":
    run_harness()