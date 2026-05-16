"""
search.py — Search anime on animesdigital.org.
"""

from urllib.parse import quote_plus
from crawler import fetch_html


def search_anime(query: str) -> list[dict]:
    """
    Search animesdigital.org for the given query.
    Returns list of {title, url} dicts.
    """
    from bs4 import BeautifulSoup

    url = f"https://animesdigital.org/?s={quote_plus(query)}"
    html, _ = fetch_html(url)
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    results = []

    for item in soup.find_all("div", class_="itemA"):
        a = item.find("a", href=True)
        title_tag = item.find(class_="title_anime")
        if a and title_tag:
            title = title_tag.get_text(strip=True)
            href = a["href"]
            if title and href:
                results.append({"title": title, "url": href})

    return results
