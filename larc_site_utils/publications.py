"""Expose a BibTeX file to templates as structured data.

This is the data-only replacement for the older bibliography plugins, which
hooked the *reader* and rewrote content bodies -- one of them by shelling out
to ``bibtex`` and scraping LaTeX out of the resulting ``.bbl``. Parsing the
file once and handing Jinja a list of dicts means:

* Markdown and AsciiDoc sites share one code path, since nothing inspects the
  content format.
* No TeX toolchain is required at build time.
* Each site renders publications with its own template rather than receiving
  markup it has to live with.

Templates get a ``publications`` global::

    {% for group in publications.by_year %}
      <h2>{{ group.year }}</h2>
      {% for pub in group.entries %}...{% endfor %}
    {% endfor %}

Settings
--------
``PUBLICATIONS_BIB``
    Path to the ``.bib`` file. Relative paths are tried as given, then against
    ``PATH``, then against ``PATH/static``. Defaults to
    ``static/publications.bib``. If the file is absent the plugin logs a
    warning and templates see an empty list.
``HIGHLIGHT_AUTHORS``
    Names to render prominently, in either ``'Luke Gessler'`` or
    ``'Gessler, Luke'`` form.
``HIGHLIGHT_AUTHORS_FROM_YAML``
    Basename (or list of basenames) of YAML data files whose ``name`` entries
    should also be highlighted -- point this at ``people`` and everyone on the
    people page is highlighted automatically as the group changes.
``PUBLICATIONS_LINK_FIELDS``
    ``[(field, label), ...]`` of extra BibTeX fields to surface as links.
``PUBLICATIONS_DOI_LINK``
    Whether an entry's DOI is offered as an extra link when it isn't already
    the entry's main link. Defaults to True.
``PUBLICATIONS_MIN_YEAR``
    Show only papers from this year onward, leaving older entries in the .bib
    untouched. Undated entries are excluded along with the older ones.
"""

import logging
import os
import re

from pelican import signals
from pybtex.database.input import bibtex

from .latex import latex_to_text, latex_to_url
from .yaml_data import load_yaml_files

logger = logging.getLogger(__name__)

DEFAULT_BIB = 'static/publications.bib'

DEFAULT_LINK_FIELDS = [
    ('pdf', 'PDF'),
    ('code', 'Code'),
    ('data', 'Data'),
    ('slides', 'Slides'),
    ('poster', 'Poster'),
    ('video', 'Video'),
    ('demo', 'Demo'),
    ('website', 'Website'),
]

_MONTHS = {
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
    'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
}

# Parsed bibliographies, keyed by (path, mtime) so that `pelican -r` picks up
# edits to the .bib without a restart.
_CACHE = {}


def _resolve_bib_path(settings):
    configured = settings.get('PUBLICATIONS_BIB', DEFAULT_BIB)
    if not configured:
        return None
    content_path = settings.get('PATH', 'content')
    candidates = [
        configured,
        os.path.join(content_path, configured),
        os.path.join(content_path, 'static', configured),
    ]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return None


def _name_key(first, last):
    """Key for comparing names across the spellings a .bib actually contains.

    Matching on surname plus first initial lets ``Luke Gessler``, ``Gessler,
    Luke`` and ``L. Gessler`` all resolve to the same person, which is the
    variation that shows up when entries come from different venues.

    Only the final word of the surname is compared, because a name like
    ``Katharina von der Wense`` reaches us two different ways: pybtex splits
    the particles off into ``prelast_names`` when the .bib writes ``von der
    Wense, Katharina``, while a name configured as a plain string doesn't get
    that treatment. The cost is that two people sharing a final surname word
    and a first initial collide, which for a cosmetic highlight is a fair
    trade against silently failing to highlight anyone with a particle.
    """
    last = re.sub(r'[^\w\s-]', '', last or '').strip().lower()
    first = re.sub(r'[^\w\s-]', '', first or '').strip().lower()
    last = last.split()[-1] if last.split() else ''
    return (last, first[:1])


def _split_name(name):
    """Split a configured name string into (first, last)."""
    name = latex_to_text(name).strip()
    if ',' in name:
        last, _, first = name.partition(',')
        return first.strip(), last.strip()
    parts = name.split()
    if len(parts) == 1:
        return '', parts[0]
    return parts[0], parts[-1]


def _names_from_yaml_value(value, found):
    """Recursively collect ``name`` fields out of parsed YAML.

    Walking rather than assuming a fixed shape means people.yaml can be
    reorganised into different sections without this needing to know.
    """
    if isinstance(value, dict):
        name = value.get('name')
        if isinstance(name, str):
            found.append(_split_name(name))
        elif isinstance(name, (list, tuple)) and name:
            parts = [str(p) for p in name]
            found.append((parts[0], parts[-1]) if len(parts) > 1 else ('', parts[0]))
        for item in value.values():
            _names_from_yaml_value(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _names_from_yaml_value(item, found)


def _highlight_keys(settings):
    names = []
    for name in settings.get('HIGHLIGHT_AUTHORS', []) or []:
        names.append(_split_name(name))

    sources = settings.get('HIGHLIGHT_AUTHORS_FROM_YAML') or []
    if isinstance(sources, str):
        sources = [sources]
    if sources:
        yaml_data = load_yaml_files(settings.get('PATH', 'content'))
        for source in sources:
            if source in yaml_data:
                _names_from_yaml_value(yaml_data[source], names)
            else:
                logger.warning(
                    'publications: HIGHLIGHT_AUTHORS_FROM_YAML names %r, '
                    'but no such YAML data file was found', source)

    return {_name_key(first, last) for first, last in names}


def _person_to_dict(person, highlight_keys):
    first = ' '.join(person.first_names + person.middle_names)
    last = ' '.join(person.prelast_names + person.last_names)
    suffix = ' '.join(person.lineage_names)

    first = latex_to_text(first)
    last = latex_to_text(last)
    suffix = latex_to_text(suffix)

    full = ' '.join(part for part in (first, last, suffix) if part)
    return {
        'first': first,
        'last': last,
        'suffix': suffix,
        'full': full,
        'highlight': _name_key(first, last) in highlight_keys,
    }


def _parse_month(value):
    if not value:
        return 0
    text = str(value).strip().lower()
    if text.isdigit():
        return int(text)
    for abbr, number in _MONTHS.items():
        if text.startswith(abbr):
            return number
    return 0


def _parse_year(value):
    match = re.search(r'(1[89]|20)\d{2}', str(value or ''))
    return int(match.group(0)) if match else None


def _venue_and_kind(entry_type, fields):
    """Work out where a paper appeared, in full, and what sort of venue it is.

    This is the long form -- the whole "Proceedings of the ..." string. An
    entry can also carry a short `venue` field ("ACL", "ComputEL"), which is
    what a publication list usually wants to show; see `_entry_to_dict`.
    """
    get = lambda name: latex_to_text(fields.get(name, ''))

    if entry_type == 'article':
        venue = get('journal') or get('journaltitle')
        return venue, 'preprint' if 'arxiv' in venue.lower() else 'journal'
    if entry_type in ('inproceedings', 'conference'):
        venue = get('booktitle')
        return venue, 'workshop' if 'workshop' in venue.lower() else 'conference'
    if entry_type == 'incollection':
        return get('booktitle'), 'chapter'
    if entry_type == 'book':
        return get('publisher'), 'book'
    if entry_type == 'phdthesis':
        return get('school'), 'thesis'
    if entry_type == 'mastersthesis':
        return get('school'), 'thesis'
    if entry_type == 'techreport':
        return get('institution'), 'report'

    venue = get('howpublished') or get('note') or get('journal')
    haystack = ' '.join([venue, get('eprint'), get('archiveprefix'), get('url')]).lower()
    return venue, 'preprint' if 'arxiv' in haystack else 'other'


def _primary_url(fields):
    url = latex_to_url(fields.get('url', ''))
    if url:
        return url
    doi = latex_to_url(fields.get('doi', ''))
    if doi:
        return doi if doi.startswith('http') else 'https://doi.org/' + doi
    eprint = latex_to_url(fields.get('eprint', ''))
    archive = fields.get('archiveprefix', '').lower()
    if eprint and ('arxiv' in archive or not archive):
        return 'https://arxiv.org/abs/' + eprint
    return ''


def _extra_links(fields, primary, link_fields, doi_link=True):
    links = []
    for field, label in link_fields:
        url = latex_to_url(fields.get(field, ''))
        if url and url != primary:
            links.append({'label': label, 'url': url})

    if doi_link:
        doi = latex_to_url(fields.get('doi', ''))
        if doi:
            doi_url = doi if doi.startswith('http') else 'https://doi.org/' + doi
            if doi_url != primary:
                links.append({'label': 'DOI', 'url': doi_url})
    return links


def _entry_to_dict(key, entry, highlight_keys, link_fields, doi_link=True):
    fields = {name.lower(): value for name, value in entry.fields.items()}
    entry_type = entry.type.lower()

    authors = [_person_to_dict(p, highlight_keys) for p in entry.persons.get('author', [])]
    editors = [_person_to_dict(p, highlight_keys) for p in entry.persons.get('editor', [])]
    venue_full, kind = _venue_and_kind(entry_type, fields)
    primary = _primary_url(fields)

    # A short `venue` field wins for display; without one the long form is
    # shown, so an entry pasted straight from the ACL Anthology is never blank.
    venue_short = latex_to_text(fields.get('venue', ''))

    return {
        'key': key,
        'type': entry_type,
        'kind': kind,
        'title': latex_to_text(fields.get('title', '')),
        'authors': authors,
        'editors': editors,
        'year': _parse_year(fields.get('year')),
        'month': _parse_month(fields.get('month')),
        'venue': venue_short or venue_full,
        'venue_full': venue_full,
        'award': latex_to_text(fields.get('award', '')),
        'pages': latex_to_text(fields.get('pages', '')),
        'volume': latex_to_text(fields.get('volume', '')),
        'number': latex_to_text(fields.get('number', '')),
        'address': latex_to_text(fields.get('address', '')),
        'publisher': latex_to_text(fields.get('publisher', '')),
        'note': latex_to_text(fields.get('note', '')),
        'abstract': latex_to_text(fields.get('abstract', '')),
        'url': primary,
        'links': _extra_links(fields, primary, link_fields, doi_link),
        'highlighted': any(a['highlight'] for a in authors),
    }


def _sort_key(pub):
    # Newest first; undated entries sort to the end rather than to 1 BC.
    return (-(pub['year'] or 0), -pub['month'], pub['title'].lower())


def load_publications(settings):
    path = _resolve_bib_path(settings)
    if path is None:
        configured = settings.get('PUBLICATIONS_BIB', DEFAULT_BIB)
        if configured != DEFAULT_BIB:
            # Only complain when a bib was actually asked for; sites without
            # publications just don't set this.
            logger.warning('publications: no BibTeX file found at %r', configured)
        return {'all': [], 'by_year': [], 'by_kind': []}

    highlight_keys = _highlight_keys(settings)
    link_fields = settings.get('PUBLICATIONS_LINK_FIELDS', DEFAULT_LINK_FIELDS)
    doi_link = settings.get('PUBLICATIONS_DOI_LINK', True)
    min_year = settings.get('PUBLICATIONS_MIN_YEAR')

    # Everything that changes the result belongs in the key, not just the file:
    # keying on the path alone would hand one site's rendering to another that
    # reads the same .bib with different settings.
    cache_key = (
        os.path.abspath(path),
        os.path.getmtime(path),
        frozenset(highlight_keys),
        tuple(tuple(pair) for pair in link_fields),
        bool(doi_link),
        min_year,
    )
    if cache_key in _CACHE:
        return _CACHE[cache_key]

    try:
        data = bibtex.Parser().parse_file(path)
    except Exception as e:
        logger.error('publications: could not parse %s: %s', path, e)
        return {'all': [], 'by_year': [], 'by_kind': []}

    entries = [
        _entry_to_dict(key, entry, highlight_keys, link_fields, doi_link)
        for key, entry in data.entries.items()
    ]

    if min_year is not None:
        # Filter here rather than in the template so that `all`, `by_year` and
        # `by_kind` all describe the same set of papers. An undated entry can't
        # be shown to fall inside the window, so it drops out with the rest.
        kept = [pub for pub in entries if pub['year'] and pub['year'] >= min_year]
        if len(kept) != len(entries):
            logger.debug('publications: %d of %d entries are from %s onward',
                         len(kept), len(entries), min_year)
        entries = kept

    entries.sort(key=_sort_key)

    by_year = []
    for pub in entries:
        if not by_year or by_year[-1]['year'] != pub['year']:
            by_year.append({'year': pub['year'], 'entries': []})
        by_year[-1]['entries'].append(pub)

    kind_order = ['journal', 'conference', 'workshop', 'chapter', 'book',
                  'thesis', 'report', 'preprint', 'other']
    by_kind = [
        {'kind': kind, 'entries': [p for p in entries if p['kind'] == kind]}
        for kind in kind_order
    ]
    by_kind = [group for group in by_kind if group['entries']]

    result = {'all': entries, 'by_year': by_year, 'by_kind': by_kind}
    _CACHE[cache_key] = result
    logger.debug('publications: loaded %d entries from %s', len(entries), path)
    return result


def add_publications(generator):
    generator.env.globals['publications'] = load_publications(generator.settings)


def register():
    signals.generator_init.connect(add_publications)
