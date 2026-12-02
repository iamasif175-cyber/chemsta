"""Turn on-screen chemistry text into something Piper can say well.

prepare(text, lang) is applied to every narration line just before TTS:
* formulas are spelled out (CH₃CH₂Br → "C H 3 C H 2 B r"), groups named (Ph → phenyl),
  symbols read as words (→ gives, ⁺ plus, α alpha, 10⁻⁴ → 10 to the power minus 4);
* Hindi: runs of English (Latin-script) words cannot be read by the Hindi voice, so they are
  phonemised with the English voice's espeak dictionary and passed as raw phonemes [[ ... ]].
  The Hindi voice (Rohan) then pronounces them as English: technical terms in English, as Asif asked.
"""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
_EN = None

SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
SUPD = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
GREEK = {"α": " alpha ", "β": " beta ", "γ": " gamma ", "δ": " delta ", "Δ": " delta ", "σ": " sigma ", "π": " pi ",
         "ψ": " psi ", "λ": " lambda ", "ν": " nu ", "μ": " mu ", "ρ": " rho ", "θ": " theta ", "ω": " omega "}
SYMS = [("⇌", " is in equilibrium with "), ("⟶", " gives "), ("→", " gives "), ("⇒", " gives "), ("≈", " about "),
        ("≥", " at least "), ("≤", " at most "), ("≫", " much greater than "), (">>", " much greater than "),
        ("≪", " much less than "), (" > ", " greater than "), (" < ", " less than "), ("×", " times "), ("±", " plus or minus "),
        ("°C", " degrees C"), ("%", " percent"), ("≡", " triple bond "), ("·", ", "), ("—", ", "), ("…", ", "),
        ("∥", " parallel to "), ("½", " half"), ("¼", " a quarter"), ("⅓", " one third"), ("•", " ")]
WORDS = {"HOMO": "homo", "LUMO": "loomo", "pKa": "p K a", "pKaH": "p K a H", "Ph": "phenyl", "Me": "methyl", "Et": "ethyl",
         "Pr": "propyl", "Bu": "butyl", "Ac": "acetyl", "Ts": "tosyl", "Ms": "mesyl", "Tf": "triflyl", "THF": "T H F",
         "t-Bu": "tert butyl", "t-BuOK": "potassium tert butoxide", "t-BuO": "tert butoxide", "i-Pr": "isopropyl",
         "n-Bu": "n butyl", "n-BuLi": "n butyl lithium", "LDA": "L D A", "NMR": "N M R", "TS": "transition state",
         "RDS": "rate determining step", "Nu": "nucleophile", "LG": "leaving group", "ee": "e e", "aq": "aqueous"}
FORMULA = re.compile(r"(?<![A-Za-z])(?:t-|i-|n-)?(?:[A-Z][a-z]?|\d+|[()])(?:[A-Z][a-z]?|[a-z]?\d+|[()]|=|–|-(?=[A-Z]))*(?:[⁺⁻]+)?(?![a-z])")
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9'\-]*(?:[ ,]+[A-Za-z0-9][A-Za-z0-9'\-]*)*")


def _spell(tok):
    """CH3CH2Br → C H 3 C H 2 B r; words in WORDS replaced; charges read."""
    if tok in WORDS:
        return WORDS[tok]
    t = tok.replace("⁺", " plus").replace("⁻", " minus").replace("=", " double bond ").replace("–", " ")
    for k in ("t-Bu", "i-Pr", "n-Bu", "Ph", "Ts", "Ms", "Ac"):
        t = t.replace(k, " " + WORDS[k] + " ")
    out = []
    for part in re.findall(r"[a-z]+ ?[a-z]*|[A-Z][a-z]?|\d+|plus|minus|double bond|[^\s]", t):
        if part.isdigit() or part in ("plus", "minus", "double bond") or len(part) > 2:
            out.append(part)
        elif part.strip() in ("(", ")"):
            continue
        else:
            out.append(" ".join(part))
    return " ".join(out)


def _formulas(s):
    def rep(m):
        tok = m.group(0)
        if tok in WORDS:
            return " " + WORDS[tok] + " "
        caps = sum(c.isupper() for c in tok)
        if (caps >= 2 or any(c.isdigit() for c in tok) or "⁺" in tok or "⁻" in tok) and not tok.isdigit():
            return " " + _spell(tok) + " "
        return tok
    return FORMULA.sub(rep, s)


def clean(text):
    s = text
    s = re.sub(r"10([⁻⁺]?)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", lambda m: "10 to the power " + ("minus " if m.group(1) == "⁻" else "") + m.group(2).translate(SUPD), s)
    s = re.sub(r"([A-Za-z])⁻¹", r"\1 inverse", s)
    for a, b in SYMS:
        s = s.replace(a, b)
    for a, b in GREEK.items():
        s = s.replace(a, b)
    s = s.translate(SUB)
    s = re.sub(r"(?<=\d)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", lambda m: " to the power " + m.group(1).translate(SUPD), s)
    s = s.translate(SUPD)
    s = re.sub(r"\bpKaH\b", " p K a H ", s); s = re.sub(r"\bpKa\b", " p K a ", s)
    s = _formulas(s)
    s = re.sub(r"\s\+\s", " plus ", s); s = re.sub(r"\s=\s", " equals ", s)
    s = s.replace(" .", ".").replace(" ;", ";")
    s = re.sub(r"\(([a-d])\)", r" \1, ", s)          # (a) → a,
    s = s.replace("(", ", ").replace(")", ", ").replace("[", " ").replace("]", " ")
    s = re.sub(r"\s*,\s*(,\s*)+", ", ", s)
    return re.sub(r"\s+", " ", s).strip(" ,")


def _en_voice():
    global _EN
    if _EN is None:
        from piper import PiperVoice
        _EN = PiperVoice.load(os.path.join(HERE, "voices", "en_US-ryan-high.onnx"))
    return _EN


def _ipa(run):
    sents = _en_voice().phonemize(run)
    return " ".join("".join(p) for p in sents).replace("[[", "").replace("]]", "").strip()


def prepare(text, lang):
    s = clean(text)
    if lang != "hi":
        return s
    # English runs inside Hindi → raw English phonemes for the Hindi voice
    def rep(m):
        run = m.group(0).strip(" ,")
        if not run:
            return m.group(0)
        return " [[ " + _ipa(run) + " ]] "
    return re.sub(r"\s+", " ", LATIN.sub(rep, s)).strip()


if __name__ == "__main__":
    import sys
    for line in sys.argv[2:]:
        print(prepare(line, sys.argv[1]))
