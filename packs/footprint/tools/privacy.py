#!/usr/bin/env python3
"""privacy.py: what never reaches the knowledge tree. Runs before anything is written.

Three layers, in order:
  1. Secrets are cut out of the line and shown as [redacted]: card numbers, ID numbers, passwords, one-time codes,
     API keys and tokens. The rest of the line stays.
  2. Always held back, whole line: explicit sexual content, and anything about a minor (a stated age under 18,
     "underage", "is a minor").
  3. Topics the user chose to leave out (brain/routines/config.json, packs.footprint.leave_out). "romance" ships ON
     by default: dating, crushes, hookups, exes, breakups, who likes whom. Any other word in the list is held back
     wherever it appears; "name: word1|word2" holds back several words under one name.

Held-back lines are not thrown away silently: they go to brain/knowledge/_build/held.jsonl (gitignored, private)
with the reason, so the user can look. Doubtful romance lines (a weak word like "date" or "love") are held back
too, unless the model check is on (packs.footprint.privacy_model_check: true): then llm.py gives a yes or no per
line, cached in _build/privacy-judged.json so a line is only ever judged once.

CLI:
  python3 packs/footprint/tools/privacy.py check "<line>"     what would happen to this line
  python3 packs/footprint/tools/privacy.py topics             the leave-out list in force
"""
import re
import sys

from common import BUILD, load_json, save_json, settings, sha

# ---------------------------------------------------------------- 1. secrets

def _luhn(digits):
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


CARD_RX = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
SSN_RX = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
TOKEN_RX = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|sk-ant-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[abpr]-[A-Za-z0-9-]{10,}"
    r"|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
    r"|[A-Fa-f0-9]{32,}|[A-Za-z0-9+/]{40,}={0,2})")
KEYWORD_RX = re.compile(
    r"(?i)\b(password|passcode|passphrase|pin|verification code|security code|one[- ]time code|otp|code|token|"
    r"api key|secret|account number|routing number|license number|passport number)\b(\s*(?:is|was|=|:|-)\s*)"
    r"(['\"]?)([^\s'\",;]{3,})")


def scrub(text):
    """Cut secrets out of one line. Returns the cleaned line."""
    if not text:
        return text

    def card(m):
        digits = re.sub(r"\D", "", m.group(0))
        return "[redacted]" if 13 <= len(digits) <= 19 and _luhn(digits) else m.group(0)

    t = CARD_RX.sub(card, text)
    t = SSN_RX.sub("[redacted]", t)
    t = TOKEN_RX.sub("[redacted]", t)
    t = KEYWORD_RX.sub(lambda m: m.group(1) + m.group(2) + "[redacted]", t)
    return t


# ---------------------------------------------------------------- 2. always held back

EXPLICIT_RX = re.compile(
    r"(?i)\bsex\b|\bsexual|\bsexted|\bsexting|porn|masturbat|fetish|\bnudes?\b|\bnaked\b|horny|erotic|genital|orgasm|"
    r"\bthreesome|\bblowjob|\bhand ?job")
MINOR_RX = re.compile(
    r"(?i)\b(?:[1-9]|1[0-7])[- ]?(?:yo|y/o|year[- ]old|years[- ]old)\b|\bunderage\b|\b(?:is|was|still) a minor\b|"
    r"\bage (?:[1-9]|1[0-7])\b")

# ---------------------------------------------------------------- 3. topics

TOPICS = {
    # strong words hold the line; weak words make it doubtful
    "romance": {
        "strong": r"\bkiss(?:ed|ing)?\b|\bmade out\b|\bmaking out\b|hook(?:ed)? ?up|\bcrush\b|\bflirt|\bboyfriend|"
                  r"\bgirlfriend|\bex-?(?:boyfriend|girlfriend|bf|gf)\b|\bbroke up\b|\bbreak ?up\b|\bdating\b|"
                  r"\bromantic|\bsituationship|\bfriends with benefits\b|\bfwb\b|\bhas feelings for\b|\blikes .{1,20} romantically",
        "weak": r"\bdate\b|\bdates\b|\blove\b|\bin love\b|\brelationship\b|\bpartner\b|\bcute\b|\bvalentine",
    },
    "health": {"strong": r"\bdiagnos|\btherapy\b|\btherapist\b|\bmedication\b|\bprescri|\bdepress|\banxiety\b|"
                         r"\bsurgery\b|\billness\b|\bdisorder\b", "weak": ""},
    "money": {"strong": r"\bsalary\b|\bdebt\b|\bloan\b|\bbank balance\b|\bnet worth\b|\bowes? \$|\$\d", "weak": ""},
    "religion": {"strong": r"\bchurch\b|\bmosque\b|\bsynagogue\b|\btemple\b|\bfaith\b|\breligio|\bprayer\b", "weak": ""},
    "politics": {"strong": r"\bvoted\b|\bdemocrat|\brepublican|\belection\b|\bpolitic", "weak": ""},
}
JUDGED = BUILD / "privacy-judged.json"


def topic_rules(leave_out):
    rules = []
    for item in leave_out or []:
        item = str(item).strip()
        if not item:
            continue
        if ":" in item:
            name, words = item.split(":", 1)
            words = [w.strip() for w in words.split("|") if w.strip()]
            rx = r"(?i)" + "|".join(r"\b" + re.escape(w) for w in words)
            rules.append((name.strip().lower(), re.compile(rx), None))
        elif item.lower() in TOPICS:
            t = TOPICS[item.lower()]
            weak = re.compile("(?i)" + t["weak"]) if t["weak"] else None
            rules.append((item.lower(), re.compile("(?i)" + t["strong"]), weak))
        else:
            rules.append((item.lower(), re.compile(r"(?i)\b" + re.escape(item)), None))
    return rules


class Filter:
    """One filter per run: reads the settings once, keeps the model verdict cache."""

    def __init__(self, leave_out=None, model_check=None):
        st = settings()
        self.rules = topic_rules(st.get("leave_out") if leave_out is None else leave_out)
        self.model_check = bool(st.get("privacy_model_check")) if model_check is None else model_check
        self.cache = load_json(JUDGED, {}) if self.model_check else {}
        self.doubtful = []          # (key, name, text) waiting for a model verdict

    def reason(self, text):
        """None when the line may go in the tree, else why it is held back."""
        if EXPLICIT_RX.search(text or ""):
            return "explicit"
        if MINOR_RX.search(text or ""):
            return "minor"
        for name, strong, weak in self.rules:
            if strong.search(text or ""):
                return f"topic:{name}"
            if weak is not None and weak.search(text or ""):
                if not self.model_check:
                    return f"topic:{name} (doubtful, held to be safe)"
                key = sha(name + "|" + text)
                verdict = self.cache.get(key)
                if verdict is None:
                    self.doubtful.append((key, name, text))
                    return f"topic:{name} (doubtful, waiting for the model check)"
                if verdict:
                    return f"topic:{name} (model check)"
        return None

    def judge_pending(self, max_calls=1):
        """Ask the model about the doubtful lines, in batches of 40. Returns the number of calls made."""
        if not self.model_check or not self.doubtful:
            return 0
        from llm import LLMError, ask
        calls = 0
        todo = list({k: (k, n, t) for k, n, t in self.doubtful}.values())
        while todo and calls < max_calls:
            batch, todo = todo[:40], todo[40:]
            lines = "\n".join(f"{i + 1}. [{n}] {t}" for i, (_, n, t) in enumerate(batch))
            prompt = ("PRIVACY CHECK. The user asked that lines about the topic in brackets never go into their notes. "
                      "For each numbered line, answer true if the line is about that topic, false if it only uses a "
                      "word in another sense. Return JSON only: {\"verdicts\": [true, false, ...]} in order.\n\n" + lines)
            try:
                out = ask(prompt)
            except LLMError as e:
                print("privacy model check skipped:", e)
                break
            calls += 1
            verdicts = (out or {}).get("verdicts") or []
            for (k, _, _), v in zip(batch, verdicts):
                self.cache[k] = bool(v)
        save_json(JUDGED, self.cache)
        self.doubtful = []
        return calls


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    f = Filter(model_check=False)
    if argv[0] == "check" and len(argv) > 1:
        line = " ".join(argv[1:])
        why = f.reason(line)
        print("held back:", why) if why else print("kept as:", scrub(line))
        return 0
    if argv[0] == "topics":
        names = [n for n, _, _ in f.rules]
        print("always held back: secrets (cut out), explicit content, anything about a minor")
        print("left out by choice:", ", ".join(names) if names else "(none)")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
