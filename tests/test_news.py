import datetime

from larc_site_utils.news import recent_articles


class FakeCategory:
    def __init__(self, name):
        self.name = name


class FakeArticle:
    def __init__(self, title, date, category='news'):
        self.title = title
        self.date = date
        self.category = FakeCategory(category)

    def __repr__(self):
        return self.title


def months_ago(n):
    """A date n whole months back from today, safe on any day of the month."""
    now = datetime.datetime.now()
    total = now.year * 12 + (now.month - 1) - n
    return datetime.datetime(total // 12, total % 12 + 1, 1)


def test_sorted_newest_first():
    old = FakeArticle('old', months_ago(2))
    new = FakeArticle('new', months_ago(1))
    assert recent_articles([old, new]) == [new, old]


def test_filters_by_category():
    news = FakeArticle('news', months_ago(1), 'news')
    story = FakeArticle('story', months_ago(1), 'stories')
    assert recent_articles([news, story], category='news') == [news]


def test_limit():
    articles = [FakeArticle(str(i), months_ago(i)) for i in range(5)]
    assert len(recent_articles(articles, limit=3)) == 3


def test_months_window_excludes_older_posts():
    fresh = FakeArticle('fresh', months_ago(1))
    stale = FakeArticle('stale', months_ago(8))
    assert recent_articles([fresh, stale], months=6) == [fresh]


def test_months_window_boundary_is_exclusive():
    # Matches the behaviour the CL home page had: a post from exactly the
    # cutoff month is already too old to show.
    boundary = FakeArticle('boundary', months_ago(6))
    assert recent_articles([boundary], months=6) == []
    assert recent_articles([boundary], months=7) == [boundary]


def test_handles_empty_and_none():
    assert recent_articles(None) == []
    assert recent_articles([]) == []


def test_article_without_category_is_skipped_when_filtering():
    orphan = FakeArticle('orphan', months_ago(1))
    orphan.category = None
    assert recent_articles([orphan], category='news') == []
    assert recent_articles([orphan]) == [orphan]
