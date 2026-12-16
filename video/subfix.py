"""Turn raw underscore subscripts in shown text (T_B, Z_eff, k_obs, ΔH_latt) into <sub> markup.
Only text outside tags and outside <svg>…</svg> blocks is touched, so ids, attributes and figures are safe."""
import re
_SVG = re.compile(r'(<svg\b.*?</svg>|<style\b.*?</style>|<script\b.*?</script>)', re.S)
_TAG = re.compile(r'(<[A-Za-z/!][^<>]*>)')   # real tags only: a bare ' < ' in text is not a tag
_SPECIAL = [(re.compile(r'(?<![\w])k_BT(?![\w])'), 'k<sub>B</sub>T'),
            (re.compile(r'(?<![\w])hcN_A(?![\w])'), 'hcN<sub>A</sub>')]
_BRACE = re.compile(r'(?<![A-Za-z0-9_\u0900-\u097F/\\.:#@-])([A-Za-zΑ-Ωα-ω]{1,4}\u0303?)_\{([^{}<>]{1,10})\}')
_PLAIN = re.compile(r'(?<![A-Za-z0-9_\u0900-\u097F/\\.:#@-])([A-Za-zΑ-Ωα-ω]{1,4}\u0303?)_([A-Za-z0-9½+−]{1,6})(?![\w])')

_EL = set("H He Li Be B C N O F Na Mg Al Si P S Cl K Ca Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Rb Sr Zr Mo Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba W Re Os Ir Pt Au Hg Tl Pb Bi Me Et Ph Ac Bu R X".split())
_FTOK = re.compile(r'(?<![\w₀-₉/\\.:#@-])((?:[A-Z][a-z]?\d*|\((?:[A-Z][a-z]?\d*)+\)\d*){2,})(?![\w])')
_SUBD = str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')
def _form(m):
    t = m.group(1)
    if t in ('SH2', 'H2BC', 'SE2', 'SN2'): return t   # mechanism and NMR-experiment names
    if not re.search(r'H\d|\)\d', t): return t          # condensed formulas only (CH3COCH3, (CH3)2CHOH, C2H5); not SN2, C1 or SMILES
    if not all(e in _EL for e in re.findall(r'[A-Z][a-z]?', t)): return t
    return re.sub(r'(?<=[A-Za-z)])\d+', lambda d: d.group(0).translate(_SUBD), t)

_PG = re.compile(r'(?<![\w-])([CDS])([0-9]{1,2}|∞)([vhd])(?![\w])')   # point groups: C2v, D4h, D∞h, D3d

_SLASH = re.compile(r'(?<=/)([A-Za-zΑ-Ωα-ω])_([A-Za-z0-9]{1,4})(?![\w.])')   # ratios like I_as/I_s

def _text(t):
    if re.search(r'[A-Z]', t):
        t = _FTOK.sub(_form, t)
        t = _PG.sub(r'\1<sub>\2\3</sub>', t)
    if '_' not in t: return t
    for p, r in _SPECIAL: t = p.sub(r, t)
    t = _BRACE.sub(r'\1<sub>\2</sub>', t)
    t = _SLASH.sub(r'\1<sub>\2</sub>', t)
    return _PLAIN.sub(r'\1<sub>\2</sub>', t)

_PAREN = re.compile(r'\s*\(([^()]*)\)')
_OPEN = re.compile(r'\s*\(([^()]*)$')
_CODE = re.compile(r'\bB1[0-9]\b')
_AUTH = re.compile(r"\b(?:Lee|Miessler(?:\s*(?:&|and)\s*Tarr)?|Crabtree|Jacobsen|Hollas|Cotton|Shriver|Housecroft|Greenwood|Atkins|Clayden|Carruthers|Pavia|Banwell|Huheey|Elschenbroich)(?:'s)?\b")
def _paren(m):
    inner = m.group(1)
    if not (_CODE.search(inner) or _AUTH.search(inner)): return m.group(0)
    rest = [p.strip() for p in re.split(r'[,;]', _AUTH.sub('', _CODE.sub('', inner)))]
    rest = [p for p in rest if p and p.lower() not in ('lee', 'problem data', 'problem आँकड़े', 'आँकड़े', 'data', 'नियम', 'rule')
            and not re.fullmatch(r'(Table|Figure|Fig\.|sec\.?|ch\.?|section)\s*[\d.]+', p) and not re.fullmatch(r'[\d.]+', p)]
    rest = [re.sub(r'^(Table|Figure)\s*[\d.]+\s*', '', p).strip() for p in rest]
    rest = [p for p in rest if p]
    return f' ({", ".join(rest)})' if rest else ''
def nosrc(t):
    """Drop book codes (B15, B17, B18 …) from shown or spoken text."""
    if not (_CODE.search(t) or _AUTH.search(t)): return t
    t = _PAREN.sub(_paren, t)
    t = _OPEN.sub(lambda m: _paren(m).rstrip(')') if _paren(m) else '', t)
    if not _CODE.search(t): return t
    t = re.sub(r"\bB1[0-9]'s\b", "the textbook's", t)
    t = re.sub(r'\b(?:by|in|of|from)\s+B1[0-9]\b', lambda m: m.group(0).split()[0] + ' the textbook', t)
    t = re.sub(r'(?<![\w])B1[0-9](?=\s+(?:की|के|का|ने|में|द्वारा|ज़ोर|बताता|देता|use|uses|gives|notes|stresses|says|lists|quotes|shows))', lambda m: 'किताब' if re.search(r'[\u0900-\u097F]', t) else ('The textbook' if m.start()==0 or t[:m.start()].rstrip().endswith(('.', '!', '?')) else 'the textbook'), t)
    t = _CODE.sub('किताब' if re.search(r'[\u0900-\u097F]', t) else 'the textbook', t)
    return t

def fix(s, nosrc=True):
    if nosrc: s = _nosrc_html(s)
    out = []
    for chunk in _SVG.split(s):
        if chunk.startswith(('<svg', '<style', '<script')): out.append(chunk); continue
        out.append(''.join(p if p.startswith('<') else _text(p) for p in _TAG.split(chunk)))
    return ''.join(out)

def _nosrc_html(s):
    if not (_CODE.search(s) or _AUTH.search(s)): return s
    out = []
    for chunk in _SVG.split(s):
        if chunk.startswith(('<svg', '<style', '<script')): out.append(chunk); continue
        out.append(''.join(p if p.startswith('<') else nosrc(p) for p in _TAG.split(chunk)))
    return ''.join(out)

if __name__ == "__main__":
    for t in ['0.693/15 = 0.0462 h⁻¹ (B18)।', '4 (B18). Others', 'a (B17, Lee) b', '(self-reduction, B18)', '(B17 Table 12.3) x', 'B17 stresses that ccp', 'B17 की Table 2.8, nonpolar', 'B17 द्वारा बताए', "B17's figure", '(B17 problem आँकड़े)', '(B18 half-equation)']:
        print(repr(nosrc(t)))
    for t in ['The blocking temperature T_B of an SMM', 'Z_eff rises', 'k_BT at 300 K', '<p class="x_y">ΔH_latt</p>',
              '<svg id="a_b"><text>T_B</text></svg> f01_sn2_mechanism', 'J_max and R_{3}', 'hcN_A / λ', 'path/a_b.svg', 'say_en']:
        print(fix(t))
