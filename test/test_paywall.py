"""The /paywall link builder."""

from urllib.parse import parse_qs, urlparse

from bot.group.paywall import normalize_url, paywall_links


def test_normalize_url():
    assert normalize_url('https://example.com/artikel') == 'https://example.com/artikel'
    assert normalize_url('http://example.com') == 'http://example.com'
    # Bare domains get the scheme.
    assert normalize_url('spiegel.de/artikel') == 'https://spiegel.de/artikel'
    assert normalize_url(' <https://example.com/x> ') == 'https://example.com/x'
    # Not URLs.
    assert normalize_url('') is None
    assert normalize_url('kein link') is None
    assert normalize_url('ftp://example.com') is None
    assert normalize_url('https://localhost') is None


def test_inline_articles_for_a_url():
    from bot.group.paywall import SERVICES, inline_articles

    articles = inline_articles('example.com/artikel')
    assert len(articles) == len(SERVICES)
    assert articles[0].title == 'archive.today'
    assert articles[0].url == 'https://archive.ph/newest/https://example.com/artikel'
    assert articles[0].input_message_content.message_text == articles[0].url
    assert inline_articles('kein link') == []


def test_paywall_links_build_every_service():
    url = 'https://example.com/artikel?x=1&y=2'
    links = dict(paywall_links(url))

    assert 'archive.today' in links and 'Wayback Machine' in links
    # Appended URLs stay complete, query parameters are encoded.
    assert links['archive.today'] == f'https://archive.ph/newest/{url}'
    assert links['Wayback Machine'] == f'https://web.archive.org/web/{url}'
    src = parse_qs(urlparse(links['removepaywall']).query)['src'][0]
    assert src == url
    assert links['smry.ai'] == f'https://smry.ai/{url}'
    assert links['Jina Reader'] == f'https://r.jina.ai/{url}'
