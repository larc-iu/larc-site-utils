from larc_site_utils.latex import latex_to_text, latex_to_url


def test_escaped_ampersand():
    # This is the bug visible on the old publications page: "ELRA \& ICCL".
    assert latex_to_text(r'ELRA \& ICCL') == 'ELRA & ICCL'


def test_protected_capitals_survive_brace_stripping():
    assert latex_to_text(r'{P}r{O}nto: Language Model Evaluations') == \
        'PrOnto: Language Model Evaluations'
    assert latex_to_text(r'e{RST}: A Signaled Graph Theory') == \
        'eRST: A Signaled Graph Theory'


def test_accents():
    assert latex_to_text(r"P{\'e}rez") == 'Pérez'
    assert latex_to_text(r"P\'erez") == 'Pérez'
    assert latex_to_text(r'K{\"u}bler') == 'Kübler'
    assert latex_to_text(r'{\v{S}}tefan') == 'Štefan'
    assert latex_to_text(r'Fran\c{c}ois') == 'François'
    assert latex_to_text(r'{\ss}') == 'ß'


def test_dashes_and_quotes():
    assert latex_to_text('7087--7098') == '7087–7098'
    assert latex_to_text('a---b') == 'a—b'
    assert latex_to_text("``quoted''") == '“quoted”'


def test_emphasis_is_unwrapped():
    assert latex_to_text(r'\emph{Computational Linguistics}') == \
        'Computational Linguistics'


def test_unknown_commands_are_dropped_but_arguments_kept():
    assert latex_to_text(r'\natexlab{a}Corpus') == 'aCorpus'
    assert latex_to_text(r'Corpus\newblock') == 'Corpus'


def test_urls_keep_double_hyphens_and_tildes():
    # latex_to_text would turn -- into an en dash and ~ into a hard space,
    # either of which silently breaks the link.
    assert latex_to_url('https://example.org/a--b') == 'https://example.org/a--b'
    assert latex_to_url('https://example.org/~luke') == 'https://example.org/~luke'


def test_urls_unescape_latex():
    assert latex_to_url(r'https://doi.org/10.1162/coli\_a\_00538') == \
        'https://doi.org/10.1162/coli_a_00538'


def test_empty_values():
    assert latex_to_text('') == ''
    assert latex_to_text(None) == ''
    assert latex_to_url(None) == ''
