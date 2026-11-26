"""
Intent Engine Evaluation Script -- ServiceDesk-AI.

Evaluates on data/intent_eval.json (held-out, never used for training).
Prints THREE sections:

  1. CLASSIFIER-ONLY accuracy
     Raw NaiveBayes predictions vs. true labels, no routing guards.

  2. END-TO-END accuracy
     Every eval query run through the full router
     (classifier + technical-keyword guard + token guard + confidence threshold).
     Reports actual routing target vs. expected target derived from the true label,
     and lists every routing mistake.

  3. SPOT-CHECK routing table
     15 hand-picked messages (security, greeting, ticket, technical) showing
     classifier intent, confidence and final route.

Usage:
    python scripts/eval_intent.py
    (run from repo root; .venv must be activated or backend/ on PYTHONPATH)
"""

import sys
import json
from pathlib import Path
from collections import defaultdict

# Make backend importable when running from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.intent_engine.intent_classifier import classify, reset_classifier
from app.services.intent_engine.router import route_intent, _has_technical_keyword
from app.config import settings

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_PATH = REPO_ROOT / "data" / "intent_eval.json"


# ---------------------------------------------------------------------------
# Helper: derive expected end-to-end routing target from the true intent label
# and the actual message text.
#
# Rules (must mirror router.py exactly):
#   greeting / thanks / goodbye:
#     short (<=INTENT_SHORT_MSG_TOKENS tokens) AND no technical keyword
#       -> expected target = intent label (handled directly)
#     otherwise -> expected target = "pipeline"
#   check_ticket_status -> expected target = "check_ticket_status"
#   create_ticket       -> expected target = "create_ticket"
#   troubleshoot        -> expected target = "pipeline"
# ---------------------------------------------------------------------------

def _expected_target(true_intent: str, message: str) -> str:
    """Return the routing target that a correct system should produce."""
    token_limit = getattr(settings, "INTENT_SHORT_MSG_TOKENS", 6)
    small_talk = {"greeting", "thanks", "goodbye"}

    if true_intent in small_talk:
        tokens = len(message.split())
        if tokens <= token_limit and not _has_technical_keyword(message):
            return true_intent          # e.g. "greeting"
        return "pipeline"

    if true_intent == "check_ticket_status":
        return "check_ticket_status"

    if true_intent == "create_ticket":
        return "create_ticket"

    # troubleshoot (or anything unrecognised)
    return "pipeline"


# ---------------------------------------------------------------------------
# Section 1 -- Classifier-only accuracy
# ---------------------------------------------------------------------------

def evaluate_classification(eval_data: list) -> float:
    print("=" * 65)
    print("SECTION 1 -- CLASSIFIER-ONLY ACCURACY (no routing guards)")
    print(f"Eval file : {EVAL_PATH}")
    print("=" * 65)

    total = len(eval_data)
    correct = 0
    per_intent_total: dict = defaultdict(int)
    per_intent_correct: dict = defaultdict(int)
    misclassified = []

    for item in eval_data:
        query    = item["query"]
        expected = item["intent"]
        predicted, confidence = classify(query)

        per_intent_total[expected] += 1
        if predicted == expected:
            correct += 1
            per_intent_correct[expected] += 1
        else:
            misclassified.append({
                "query":      query,
                "expected":   expected,
                "predicted":  predicted,
                "confidence": round(confidence, 3),
            })

    overall_acc = correct / total if total > 0 else 0.0
    print(f"\nOverall accuracy : {correct}/{total} = {overall_acc:.1%}\n")

    print("Per-intent accuracy:")
    for intent in sorted(per_intent_total.keys()):
        t = per_intent_total[intent]
        c = per_intent_correct[intent]
        acc = c / t if t > 0 else 0.0
        print(f"  {intent:<25} {c:2}/{t:2}  ({acc:.0%})")

    if misclassified:
        print(f"\nMisclassified ({len(misclassified)}):")
        for m in misclassified:
            print(
                f"  [{m['expected']} -> {m['predicted']} conf={m['confidence']}]"
                f"  \"{m['query']}\""
            )
    else:
        print("\nNo misclassifications.")

    return overall_acc


# ---------------------------------------------------------------------------
# Section 2 -- End-to-end accuracy
# ---------------------------------------------------------------------------

def evaluate_end_to_end(eval_data: list) -> float:
    """
    Run each of the 48 eval queries through the real router
    (classifier + technical-keyword guard + token guard + confidence threshold).

    For each query compute:
      expected_target  -- what a correct system should do (from true label + guard rules)
      actual_target    -- what route_intent() actually returns

    A mistake is when actual_target != expected_target.
    """
    print("\n" + "=" * 65)
    print("SECTION 2 -- END-TO-END ACCURACY (full router, USE_INTENT=True)")
    print("=" * 65)

    # Enable the intent layer for routing
    settings.USE_INTENT = True

    total   = len(eval_data)
    correct = 0
    per_intent_total: dict   = defaultdict(int)
    per_intent_correct: dict = defaultdict(int)
    mistakes = []

    for item in eval_data:
        query      = item["query"]
        true_label = item["intent"]

        expected = _expected_target(true_label, query)
        actual_intent, actual_conf, actual_target = route_intent(query, {})

        per_intent_total[true_label] += 1
        if actual_target == expected:
            correct += 1
            per_intent_correct[true_label] += 1
        else:
            mistakes.append({
                "query":        query,
                "true_label":   true_label,
                "expected":     expected,
                "actual_intent": actual_intent,
                "actual_conf":  round(actual_conf, 3),
                "actual_target": actual_target,
            })

    overall_acc = correct / total if total > 0 else 0.0
    print(f"\nOverall end-to-end accuracy : {correct}/{total} = {overall_acc:.1%}\n")

    print("Per-intent end-to-end accuracy:")
    for intent in sorted(per_intent_total.keys()):
        t = per_intent_total[intent]
        c = per_intent_correct[intent]
        acc = c / t if t > 0 else 0.0
        print(f"  {intent:<25} {c:2}/{t:2}  ({acc:.0%})")

    if mistakes:
        print(f"\nEnd-to-end mistakes ({len(mistakes)}):")
        hdr = f"  {'Query':<45} {'True label':<22} {'Expected target':<22} {'Actual intent':<22} {'Conf':>5}  Actual target"
        print(hdr)
        print("  " + "-" * (len(hdr) - 2))
        for m in mistakes:
            print(
                f"  {m['query'][:43]:<45} "
                f"{m['true_label']:<22} "
                f"{m['expected']:<22} "
                f"{m['actual_intent']:<22} "
                f"{m['actual_conf']:>5.3f}  "
                f"{m['actual_target']}"
            )
    else:
        print("\nNo end-to-end mistakes.")

    # Restore default
    settings.USE_INTENT = False
    return overall_acc


# ---------------------------------------------------------------------------
# Section 3 -- Spot-check routing table (15 hand-picked messages)
# ---------------------------------------------------------------------------

SPOT_CHECK_CASES = [
    # (message, note)
    ("Help, my account was hacked",             "SECURITY: bypass intent router via triage"),
    ("Our files are encrypted by ransomware",    "SECURITY: P1 escalation via triage"),
    ("Hello",                                    "GREETING:  short+clean -> handled directly"),
    ("Hi",                                       "GREETING:  short+clean -> handled directly"),
    ("Thanks",                                   "THANKS:    short+clean -> handled directly"),
    ("Goodbye",                                  "GOODBYE:   short+clean -> handled directly"),
    ("hi, my VPN is down",                       "TRICKY: greeting+tech -> pipeline"),
    ("thanks but wifi still not working",        "TRICKY: thanks+tech -> pipeline"),
    ("Show me my tickets",                       "CHECK_TICKET_STATUS -> handler"),
    ("Please create a ticket",                   "CREATE_TICKET -> handler"),
    ("Register a support request on my behalf",  "CREATE_TICKET -> handler (was broken before fix)"),
    ("My laptop is running very slowly",         "TROUBLESHOOT -> pipeline"),
    ("The printer is offline",                   "TROUBLESHOOT -> pipeline"),
    ("I cannot connect to the VPN",              "TROUBLESHOOT -> pipeline"),
    ("Outlook is not syncing my emails",         "TROUBLESHOOT -> pipeline"),
]


def evaluate_spot_check():
    print("\n" + "=" * 65)
    print("SECTION 3 -- SPOT-CHECK ROUTING TABLE (USE_INTENT=True)")
    print("=" * 65)

    settings.USE_INTENT = True

    col_msg   = 44
    col_int   = 22
    col_conf  =  5
    col_route = 22

    header = (
        f"  {'Message':<{col_msg}} "
        f"{'Classified as':<{col_int}} "
        f"{'Conf':>{col_conf}}  "
        f"{'Route':<{col_route}} "
        f"Note"
    )
    print(header)
    print("  " + "-" * (len(header) - 2))

    for msg, note in SPOT_CHECK_CASES:
        intent, conf, target = route_intent(msg, {})
        print(
            f"  {msg[:col_msg - 1]:<{col_msg}} "
            f"{intent:<{col_int}} "
            f"{conf:>{col_conf}.2f}  "
            f"{target:<{col_route}} "
            f"{note}"
        )

    settings.USE_INTENT = False


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Load eval data once; both evaluation sections share it
    with open(EVAL_PATH, encoding="utf-8") as f:
        eval_data = json.load(f)

    # Reset classifier singleton so it retrains fresh on current intents.json
    reset_classifier()

    clf_acc  = evaluate_classification(eval_data)
    e2e_acc  = evaluate_end_to_end(eval_data)
    evaluate_spot_check()

    print("\n" + "=" * 65)
    print("SUMMARY")
    print("=" * 65)
    print(f"  Classifier-only accuracy : {clf_acc:.1%}")
    print(f"  End-to-end accuracy      : {e2e_acc:.1%}")
    print(
        "\n  Note: end-to-end > classifier-only because the technical-keyword\n"
        "  guard routes tricky hybrid queries (e.g. 'thanks but wifi broken')\n"
        "  to the pipeline even when the classifier is wrong."
    )
    print()
    sys.exit(0)
