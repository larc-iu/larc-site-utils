# larc-site-utils

Shared Pelican plugins for the academic sites the LARC group maintains:

* [larc-iu.github.io](https://github.com/larc-iu/larc-iu.github.io) — the group site
* [cl.indiana.edu](https://github.com/larc-iu/cl.indiana.edu) — IU Computational Linguistics
* [lgessler.com](https://github.com/lgessler/lgessler.github.io) — personal site

It exists so those three stop keeping divergent copies of the same `plugins/`
directory. It is internal, unversioned, and installed straight off `master`.

## Install

In `requirements.txt`:

```
larc-site-utils @ git+https://github.com/larc-iu/larc-site-utils@master
```

Then in `pelicanconf.py`:

```python
PLUGINS = [
    'larc_site_utils.yaml_data',
    'larc_site_utils.publications',
    'larc_site_utils.news',
]
```

There is no release process. Push to `master` and the next site build picks it
up — CI installs fresh every time, but a local `.venv` will need a
`pip install --force-reinstall` (or `uv pip install --reinstall`) to see changes.

## Design

**The plugins hand templates data, never markup.** Nothing here inspects or
rewrites content bodies, which is what lets a Markdown site and an AsciiDoc
site share the same code, and what lets each site render the same data in its
own theme. The bibliography plugins this replaced did the opposite: they hooked
the reader, and one of them shelled out to `bibtex` and scraped LaTeX out of
the resulting `.bbl`.

## Plugins

### `larc_site_utils.yaml_data`

Every `.yaml`/`.yml` file under `PATH` becomes `yaml_data[<basename>]` in
templates, so `content/people.yaml` is `yaml_data.people`.

```jinja
{% for section, people in yaml_data.people.items() %}
  <h2>{{ section|replace('_', ' ')|title }}</h2>
  {% for person in people %}{{ person.name|join(' ') }}{% endfor %}
{% endfor %}
```

A malformed file is logged and skipped rather than failing the build.

### `larc_site_utils.publications`

Parses a BibTeX file with pybtex and exposes a `publications` global:

```jinja
{% for group in publications.by_year %}
  <h2>{{ group.year }}</h2>
  {% for pub in group.entries %}
    {% for a in pub.authors %}
      <span class="{% if a.highlight %}pub-author-highlight{% endif %}">{{ a.full }}</span>
    {% endfor %}
    <a href="{{ pub.url }}">{{ pub.title }}</a> — {{ pub.venue }} ({{ pub.year }})
    {% for link in pub.links %}<a href="{{ link.url }}">{{ link.label }}</a>{% endfor %}
  {% endfor %}
{% endfor %}
```

`publications.all` is a flat list newest-first; `publications.by_year` and
`publications.by_kind` are groupings of it. Each entry has `key`, `title`,
`authors`, `editors`, `year`, `month`, `venue`, `kind`, `pages`, `volume`,
`number`, `address`, `publisher`, `note`, `abstract`, `url`, `links`, and
`highlighted`.

`kind` is one of `journal`, `conference`, `workshop`, `chapter`, `book`,
`thesis`, `report`, `preprint`, `other`, inferred from the entry type and the
venue name (a `booktitle` mentioning "workshop" is a workshop).

`url` is the entry's `url`, falling back to a DOI link, then to an arXiv
`eprint` link.

| Setting | Default | Meaning |
| --- | --- | --- |
| `PUBLICATIONS_BIB` | `static/publications.bib` | Tried as given, then under `PATH`, then under `PATH/static`. |
| `HIGHLIGHT_AUTHORS` | `[]` | Names to mark, as `'Luke Gessler'` or `'Gessler, Luke'`. |
| `HIGHLIGHT_AUTHORS_FROM_YAML` | `None` | YAML basename(s) whose `name` fields also get marked — point it at `people` and the people page keeps itself in sync. |
| `PUBLICATIONS_LINK_FIELDS` | PDF, Code, Data, Slides, Poster, Video, Demo, Website | Extra `.bib` fields surfaced as links. |
| `PUBLICATIONS_DOI_LINK` | `True` | Offer an entry's DOI as an extra link when it isn't already the main link. |
| `PUBLICATIONS_MIN_YEAR` | `None` | Show only papers from this year onward. Older and undated entries stay in the `.bib` but aren't rendered. |

Extra links live in the `.bib` as non-standard fields. LaTeX ignores unknown
fields, so entries stay valid:

```bibtex
@inproceedings{gessler-2024-pronto,
    title = "{P}r{O}nto: Language Model Evaluations for 859 Languages",
    ...
    code = "https://github.com/lgessler/pronto",
    slides = "https://example.org/pronto-slides.pdf",
}
```

Author highlighting matches on surname plus first initial, so `Gessler, Luke`
and `Gessler, L.` both hit. Only the last word of a surname is compared, since
particles (`von der Wense`) reach the matcher differently depending on how the
`.bib` spells the name.

### `larc_site_utils.news`

Adds a `recent_articles` function to templates:

```jinja
{% for article in recent_articles(articles, category='news', limit=3, months=6) %}
```

`months` counts whole calendar months, and the boundary is exclusive — with
`months=6`, a post from the same month six months ago is already too old. Drop
`limit` and `months` to get the whole category, newest first.

### `larc_site_utils.asciidoc_reader`

The stock pelican-plugins AsciiDoc reader, vendored so AsciiDoc sites don't
need their own copy. Requires `asciidoc` or `asciidoctor` on PATH.

```python
PLUGINS = ['larc_site_utils.asciidoc_reader']
```

## Development

```sh
uv venv .venv
uv pip install --python .venv/bin/python -e . pytest
.venv/bin/python -m pytest tests/
```
