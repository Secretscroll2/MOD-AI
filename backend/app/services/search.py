import re
import httpx
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from app.config import settings

class SearchService:
    async def perform_search(self, query: str, num_results: int = 5) -> List[Dict[str, Any]]:
        """
        Main query router. Prioritizes Serper API if key is present, otherwise falls back to DuckDuckGo HTML parser.
        """
        if settings.SERPER_API_KEY:
            try:
                return await self._search_serper(query, num_results)
            except Exception:
                pass
                
        return await self._search_duckduckgo(query, num_results)

    async def scrape_url(self, url: str) -> str:
        """
        Scrapes a URL, extracts primary text and strips HTML tags.
        """
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                res = await client.get(url, headers=headers)
                res.raise_for_status()
                
            soup = BeautifulSoup(res.text, "html.parser")
            
            # Remove scripts, styles, header, footer navigation elements
            for element in soup(["script", "style", "nav", "header", "footer", "form"]):
                element.decompose()
                
            text = soup.get_text(separator="\n")
            
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text_cleaned = "\n".join(chunk for chunk in chunks if chunk)
            
            # Truncate to reasonable token limit (e.g. 8000 characters)
            return text_cleaned[:8000]
        except Exception as e:
            return f"[Error scraping URL: {str(e)}]"

    async def _search_serper(self, query: str, num_results: int) -> List[Dict[str, Any]]:
        url = "https://google.serper.dev/search"
        payload = {"q": query, "num": num_results}
        headers = {
            "X-API-KEY": settings.SERPER_API_KEY,
            "Content-Type": "application/json"
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(url, json=payload, headers=headers)
            res.raise_for_status()
            res_json = res.json()
            
        results = []
        for item in res_json.get("organic", []):
            results.append({
                "title": item.get("title", ""),
                "url": item.get("link", ""),
                "snippet": item.get("snippet", "")
            })
        return results

    async def _search_duckduckgo(self, query: str, num_results: int) -> List[Dict[str, Any]]:
        """
        Fallback DuckDuckGo scraper using HTML version.
        Requires no API keys.
        """
        url = "https://html.duckduckgo.com/html/"
        payload = {"q": query}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(url, data=payload, headers=headers)
                res.raise_for_status()
                
            soup = BeautifulSoup(res.text, "html.parser")
            results = []
            
            # Find result links in DuckDuckGo HTML template
            links = soup.find_all("a", class_="result__snippet")
            for link in links[:num_results]:
                parent = link.parent.parent
                title_elem = parent.find("a", class_="result__url")
                if title_elem:
                    title = title_elem.get_text().strip()
                    href = title_elem.get("href", "")
                    
                    # Unpack DuckDuckGo redirect link e.g. //duckduckgo.com/l/?uddg=https%3A%2F%2F...
                    match = re.search(r"uddg=([^&]+)", href)
                    if match:
                        from urllib.parse import unquote
                        href = unquote(match.group(1))
                        
                    snippet = link.get_text().strip()
                    results.append({
                        "title": title,
                        "url": href,
                        "snippet": snippet
                    })
            return results
        except Exception:
            return []

search_service = SearchService()
