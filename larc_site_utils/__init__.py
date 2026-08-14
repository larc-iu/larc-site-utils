"""Shared Pelican plugins for the LARC group's academic sites.

Each submodule is a standalone Pelican plugin; list the ones you want in
``PLUGINS``, e.g.::

    PLUGINS = [
        'larc_site_utils.yaml_data',
        'larc_site_utils.publications',
        'larc_site_utils.news',
    ]

The plugins deliberately expose *data* to templates rather than generating
markup, so that sites written in different formats (Markdown, AsciiDoc) can
share them and each keep its own look.
"""

__version__ = '0.1.0'
