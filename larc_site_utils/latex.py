"""Convert the LaTeX fragments found in BibTeX fields into plain Unicode text.

BibTeX files carry LaTeX markup: ``ELRA \\& ICCL``, ``P{\\'e}rez``, ``pages =
{7087--7098}``, and brace-protected capitals like ``e{RST}``. Rendering those
strings into HTML unchanged is what produces the stray backslashes you see on
sites that dump BibTeX straight onto the page.

This module is deliberately small and dependency-free rather than a general
LaTeX engine: it handles the constructs that actually occur in bibliographies
exported by the ACL Anthology, DBLP, and Google Scholar.
"""

import re
import unicodedata

# \'e and friends. The value is the combining mark that follows the base
# character; composing then normalising to NFC yields the precomposed glyph.
_COMBINING = {
    "'": '\u0301',   # acute
    '`': '\u0300',   # grave
    '^': '\u0302',   # circumflex
    '"': '\u0308',   # diaeresis
    '~': '\u0303',   # tilde
    '=': '\u0304',   # macron
    '.': '\u0307',   # dot above
    'u': '\u0306',   # breve
    'v': '\u030c',   # caron
    'H': '\u030b',   # double acute
    'r': '\u030a',   # ring above
    'c': '\u0327',   # cedilla
    'k': '\u0328',   # ogonek
    'b': '\u0331',   # macron below
    'd': '\u0323',   # dot below
}

# Standalone glyph commands. Ordered longest-first when applied so that \o
# doesn't shadow \oe.
_GLYPHS = {
    r'\ss': 'ß', r'\ae': 'æ', r'\AE': 'Æ', r'\oe': 'œ', r'\OE': 'Œ',
    r'\aa': 'å', r'\AA': 'Å', r'\o': 'ø', r'\O': 'Ø',
    r'\l': 'ł', r'\L': 'Ł', r'\i': 'ı', r'\j': 'ȷ',
    r'\dag': '†', r'\ddag': '‡', r'\pounds': '£', r'\copyright': '©',
    r'\ldots': '…', r'\dots': '…',
}

# Characters that only need escaping because LaTeX gives them special meaning.
_ESCAPES = {
    r'\&': '&', r'\%': '%', r'\$': '$', r'\#': '#', r'\_': '_',
    r'\{': '\x00LBRACE\x00', r'\}': '\x00RBRACE\x00',
    r'\textbackslash': '\\',
}

# Commands whose argument is kept and whose emphasis we drop, since these
# fields end up inside our own markup.
_UNWRAP = re.compile(
    r'\\(?:emph|textit|textbf|textsc|texttt|textrm|textnormal|mbox|text|url|href)'
    r'\s*\{([^{}]*)\}'
)

_ACCENT_BRACED = re.compile(r"\\([`'^\"~=.]|[uvcHrkbd])\s*\{\s*(\\?[a-zA-Z])\s*\}")
_ACCENT_BARE = re.compile(r"\\([`'^\"~=.])\s*(\\?[a-zA-Z])")
_ACCENT_BARE_ALPHA = re.compile(r"\\([uvcHrkbd])\s+(\\?[a-zA-Z])")

_DOTLESS = {'\\i': 'i', '\\j': 'j'}


def _apply_accent(mark_key, base):
    """Compose a base letter with a combining mark, e.g. ('\\'', 'e') -> 'é'."""
    base = _DOTLESS.get(base, base)
    return unicodedata.normalize('NFC', base + _COMBINING[mark_key])


def _strip_braces(text):
    """Remove grouping braces, innermost first, leaving their contents.

    Brace-protected capitals survive as written, which is what we want:
    ``{P}r{O}nto`` becomes ``PrOnto`` and ``e{RST}`` becomes ``eRST``.
    """
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r'\{([^{}]*)\}', r'\1', text)
    return text.replace('{', '').replace('}', '')


def _decode_commands(text):
    for pattern, repl in (
        (_ACCENT_BRACED, lambda m: _apply_accent(m.group(1), m.group(2))),
        (_ACCENT_BARE_ALPHA, lambda m: _apply_accent(m.group(1), m.group(2))),
        (_ACCENT_BARE, lambda m: _apply_accent(m.group(1), m.group(2))),
    ):
        text = pattern.sub(repl, text)

    for command in sorted(_GLYPHS, key=len, reverse=True):
        # Require a non-letter boundary so \aa doesn't fire inside \aardvark.
        text = re.sub(re.escape(command) + r'(?![a-zA-Z])', _GLYPHS[command], text)

    for escape, replacement in _ESCAPES.items():
        text = text.replace(escape, replacement)

    prev = None
    while prev != text:
        prev = text
        text = _UNWRAP.sub(r'\1', text)

    # Whatever commands are left are ones we don't render; drop the command but
    # keep any argument text.
    text = re.sub(r'\\[a-zA-Z]+\s*\{([^{}]*)\}', r'\1', text)
    text = re.sub(r'\\[a-zA-Z]+\s*', '', text)
    text = re.sub(r'\\(.)', r'\1', text)

    return text


def latex_to_text(value):
    """Convert a BibTeX field into display text."""
    if not value:
        return ''
    text = str(value)
    text = text.replace('\n', ' ').replace('\t', ' ')
    text = text.replace('~', '\u00a0')
    text = _decode_commands(text)
    text = _strip_braces(text)
    text = text.replace('---', '\u2014').replace('--', '\u2013')
    text = text.replace('``', '\u201c').replace("''", '\u201d')
    text = text.replace('\x00LBRACE\x00', '{').replace('\x00RBRACE\x00', '}')
    text = re.sub(r'[ \u00a0]{2,}', ' ', text)
    return text.strip()


def latex_to_url(value):
    """Convert a BibTeX field holding a URL or DOI.

    Same idea as :func:`latex_to_text` minus the typographic substitutions,
    which would corrupt a URL: ``--`` is legal in a path and must not become an
    en dash, and ``~`` is a real URL character rather than a hard space.
    """
    if not value:
        return ''
    text = str(value).strip()
    for escape, replacement in _ESCAPES.items():
        text = text.replace(escape, replacement)
    text = text.replace('\x00LBRACE\x00', '{').replace('\x00RBRACE\x00', '}')
    text = _strip_braces(text)
    return text.strip()
