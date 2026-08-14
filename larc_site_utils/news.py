"""A ``recent_articles`` helper for templates.

Sites that keep news as dated articles all want the same two things: the full
list for the news page, and "the last few, but nothing stale" for the home
page. Doing that in Jinja means an accumulator loop plus a precomputed cutoff
in the config, which is how it ended up spread across three files on the CL
site. This collapses it to::

    {% for article in recent_articles(articles, category='news', limit=3, months=6) %}

Settings
--------
None. Everything is passed at the call site.
"""

import datetime

from pelican import signals


def recent_articles(articles, category=None, limit=None, months=None):
    """Return articles newest-first, optionally filtered by category and age.

    ``months`` counts back in whole calendar months rather than days, so a
    six-month window on the 3rd of August reaches back to the whole of
    February. Whole months keep the home page stable: a post doesn't vanish
    partway through the day it turns 180 days old.
    """
    selected = list(articles or [])

    if category is not None:
        selected = [a for a in selected
                    if getattr(a, 'category', None) is not None
                    and a.category.name == category]

    if months is not None:
        now = datetime.datetime.now()
        cutoff = now.year * 12 + now.month - months
        selected = [a for a in selected
                    if (a.date.year * 12 + a.date.month) > cutoff]

    selected.sort(key=lambda a: a.date, reverse=True)

    if limit is not None:
        selected = selected[:limit]

    return selected


def add_news_helpers(generator):
    generator.env.globals['recent_articles'] = recent_articles


def register():
    signals.generator_init.connect(add_news_helpers)
