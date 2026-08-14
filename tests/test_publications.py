import textwrap

import pytest

from larc_site_utils.publications import load_publications

BIB = r"""
@inproceedings{marashian-etal-2025-priest,
    title = "From Priest to Doctor: Domain Adaptation for {NMT}",
    author = "Marashian, Ali and Gessler, Luke and von der Wense, Katharina",
    booktitle = "Proceedings of COLING",
    month = jan,
    year = "2025",
    address = "Abu Dhabi, UAE",
    publisher = "ELRA \& ICCL",
    url = "https://aclanthology.org/2025.coling-main.472/",
    doi = "10.1234/coling.472",
    pages = "7087--7098",
    code = "https://github.com/example/priest",
}

@article{coli2024,
    author = {Zeldes, Amir and Gessler, Luke},
    title = {e{RST}: A Signaled Graph Theory},
    journal = {Computational Linguistics},
    year = {2024},
    month = {11},
    doi = {10.1162/coli\_a\_00538},
}

@inproceedings{workshop2024,
    title = "{NLP} for Language Documentation",
    author = "Gessler, L. and von der Wense, Katharina",
    booktitle = "Proceedings of the 4th Workshop on NLP",
    year = "2024",
    month = jun,
}

@misc{preprint2023,
    title = "A Preprint",
    author = "Nobody, Anne",
    eprint = "2301.00001",
    archivePrefix = "arXiv",
    year = "2023",
}

@inproceedings{short2022,
    title = "Short Venue Entry",
    author = "Gessler, Luke",
    booktitle = "Proceedings of the 5th Workshop on Computational Methods",
    venue = "ComputEL",
    award = "Best Paper",
    year = "2022",
}
"""


@pytest.fixture
def bib_path(tmp_path):
    path = tmp_path / 'publications.bib'
    path.write_text(textwrap.dedent(BIB), encoding='utf-8')
    return path


def load(bib_path, **settings):
    settings.setdefault('PATH', str(bib_path.parent))
    settings['PUBLICATIONS_BIB'] = str(bib_path)
    return load_publications(settings)


def test_missing_bib_is_not_fatal(tmp_path):
    result = load_publications({'PATH': str(tmp_path),
                                'PUBLICATIONS_BIB': 'nope.bib'})
    assert result == {'all': [], 'by_year': [], 'by_kind': []}


def test_entries_are_sorted_newest_first(bib_path):
    pubs = load(bib_path)
    assert [p['year'] for p in pubs['all']] == [2025, 2024, 2024, 2023, 2022]
    # Within 2024, November sorts ahead of June.
    assert pubs['all'][1]['key'] == 'coli2024'


def test_grouping_by_year(bib_path):
    groups = load(bib_path)['by_year']
    assert [g['year'] for g in groups] == [2025, 2024, 2023, 2022]
    assert len(groups[1]['entries']) == 2


def test_venue_and_kind_classification(bib_path):
    by_key = {p['key']: p for p in load(bib_path)['all']}
    assert by_key['marashian-etal-2025-priest']['kind'] == 'conference'
    assert by_key['coli2024']['kind'] == 'journal'
    assert by_key['coli2024']['venue'] == 'Computational Linguistics'
    # A booktitle mentioning a workshop is a workshop, not a conference.
    assert by_key['workshop2024']['kind'] == 'workshop'
    assert by_key['preprint2023']['kind'] == 'preprint'


def test_latex_is_decoded_in_fields(bib_path):
    pub = load(bib_path)['all'][0]
    assert pub['title'] == 'From Priest to Doctor: Domain Adaptation for NMT'
    assert pub['publisher'] == 'ELRA & ICCL'
    assert pub['pages'] == '7087–7098'


def test_doi_becomes_primary_url_when_no_url_field(bib_path):
    by_key = {p['key']: p for p in load(bib_path)['all']}
    assert by_key['coli2024']['url'] == 'https://doi.org/10.1162/coli_a_00538'
    # And isn't then repeated as an extra link.
    assert by_key['coli2024']['links'] == []


def test_arxiv_eprint_becomes_url(bib_path):
    by_key = {p['key']: p for p in load(bib_path)['all']}
    assert by_key['preprint2023']['url'] == 'https://arxiv.org/abs/2301.00001'


def test_extra_link_fields_are_surfaced(bib_path):
    pub = load(bib_path)['all'][0]
    assert {'label': 'Code', 'url': 'https://github.com/example/priest'} in pub['links']


def test_highlight_from_explicit_list(bib_path):
    pubs = load(bib_path, HIGHLIGHT_AUTHORS=['Luke Gessler'])
    by_key = {p['key']: p for p in pubs['all']}

    authors = by_key['marashian-etal-2025-priest']['authors']
    assert [a['highlight'] for a in authors] == [False, True, False]
    assert by_key['marashian-etal-2025-priest']['highlighted'] is True
    assert by_key['preprint2023']['highlighted'] is False


def test_highlight_matches_initial_only_spelling(bib_path):
    # The .bib spells the same person "Gessler, Luke" in one entry and
    # "Gessler, L." in another; both must highlight.
    pubs = load(bib_path, HIGHLIGHT_AUTHORS=['Gessler, Luke'])
    by_key = {p['key']: p for p in pubs['all']}
    assert by_key['workshop2024']['authors'][0]['highlight'] is True


def test_highlight_handles_multiword_surnames(bib_path):
    pubs = load(bib_path, HIGHLIGHT_AUTHORS=['Katharina von der Wense'])
    by_key = {p['key']: p for p in pubs['all']}
    authors = by_key['marashian-etal-2025-priest']['authors']
    assert authors[2]['last'] == 'von der Wense'
    assert authors[2]['highlight'] is True


def test_highlight_from_yaml(bib_path, tmp_path):
    (tmp_path / 'people.yaml').write_text(textwrap.dedent("""
        pi:
          - name: ["Luke", "Gessler"]
            degree: "Assistant Professor"
        ms_students:
          - name: ["Anne", "Nobody"]
    """), encoding='utf-8')

    pubs = load(bib_path, HIGHLIGHT_AUTHORS_FROM_YAML='people')
    by_key = {p['key']: p for p in pubs['all']}
    assert by_key['coli2024']['authors'][1]['highlight'] is True   # Gessler
    assert by_key['coli2024']['authors'][0]['highlight'] is False  # Zeldes
    assert by_key['preprint2023']['authors'][0]['highlight'] is True  # Nobody


def test_short_venue_field_wins_for_display(bib_path):
    by_key = {p['key']: p for p in load(bib_path)['all']}
    pub = by_key['short2022']
    assert pub['venue'] == 'ComputEL'
    assert pub['venue_full'] == 'Proceedings of the 5th Workshop on Computational Methods'
    # The long form still drives classification, so this stays a workshop.
    assert pub['kind'] == 'workshop'


def test_venue_falls_back_to_long_form(bib_path):
    by_key = {p['key']: p for p in load(bib_path)['all']}
    pub = by_key['marashian-etal-2025-priest']
    assert pub['venue'] == 'Proceedings of COLING'
    assert pub['venue_full'] == 'Proceedings of COLING'


def test_doi_link_can_be_suppressed(bib_path):
    # priest has both a url and a doi, so by default the doi shows up as an
    # extra link alongside the main one.
    default = {p['key']: p for p in load(bib_path)['all']}
    assert {'label': 'DOI', 'url': 'https://doi.org/10.1234/coling.472'} \
        in default['marashian-etal-2025-priest']['links']

    without = load(bib_path, PUBLICATIONS_DOI_LINK=False)
    assert not any(link['label'] == 'DOI'
                   for p in without['all'] for link in p['links'])
    # Other link fields are unaffected.
    suppressed = {p['key']: p for p in without['all']}
    assert {'label': 'Code', 'url': 'https://github.com/example/priest'} \
        in suppressed['marashian-etal-2025-priest']['links']


def test_min_year_filters_all_views_consistently(bib_path):
    pubs = load(bib_path, PUBLICATIONS_MIN_YEAR=2024)

    assert [p['year'] for p in pubs['all']] == [2025, 2024, 2024]
    assert [g['year'] for g in pubs['by_year']] == [2025, 2024]
    # by_kind is filtered too, rather than still describing the whole file.
    assert sum(len(g['entries']) for g in pubs['by_kind']) == 3
    assert 'preprint2023' not in {p['key'] for p in pubs['all']}


def test_min_year_unset_keeps_everything(bib_path):
    assert len(load(bib_path)['all']) == 5


def test_min_year_drops_undated_entries(tmp_path):
    path = tmp_path / 'undated.bib'
    path.write_text(textwrap.dedent("""
        @misc{nodate,
            title = "Undated Thing",
            author = "Nobody, Anne",
        }
        @misc{dated,
            title = "Dated Thing",
            author = "Nobody, Anne",
            year = "2025",
        }
    """), encoding='utf-8')

    assert len(load(path)['all']) == 2
    kept = load(path, PUBLICATIONS_MIN_YEAR=2024)['all']
    assert [p['key'] for p in kept] == ['dated']


def test_award_field(bib_path):
    by_key = {p['key']: p for p in load(bib_path)['all']}
    assert by_key['short2022']['award'] == 'Best Paper'
    assert by_key['coli2024']['award'] == ''


def test_author_full_names(bib_path):
    pub = load(bib_path)['all'][0]
    assert [a['full'] for a in pub['authors']] == [
        'Ali Marashian', 'Luke Gessler', 'Katharina von der Wense',
    ]
