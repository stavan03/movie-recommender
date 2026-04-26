import os
from typing import List, Dict, Any, Optional

import requests
from dotenv import load_dotenv

load_dotenv()  # load .env variables

class TMDBClient:
    """
    Minimal TMDB client
    """

    BASE_URL = "https://api.themoviedb.org/3"

    def _get(self, path: str, **params):
        url = f"{self.BASE_URL}{path}"
        resp = self.session.get(url,params=params, timeout=15)
        resp.raise_for_status()
        return resp.json()
    

    @staticmethod
    def _normalize_movie_summary(m: Dict[str, Any]) -> Dict[str, Any]:
        release_date = (m.get("release_date") or "").strip()
        year = int(release_date[:4]) if release_date[:4].isdigit() else None

        return {
            "id": m.get("id"),
            "title": m.get("title") or m.get("name") or "",
            "year": year,
            "popularity": m.get("popularity", 0.0),
            "vote_average": m.get("vote_average", 0.0),
            "genre_ids": m.get("genre_ids", []),
        }


    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key or os.getenv("TMDB_API_KEY")
        if not self.api_key:
            raise RuntimeError("TMDB_API_KEY is missing. Put it in your .env")

        self.session = requests.Session()
        self.session.params = {"api_key": self.api_key}

    def search_movie_titles(self, query: str, grab_limit: int = 5, language: str = "en-US", include_adult: bool = False, year: Optional[int] = None) -> List[Dict[str, Any]]:
        #1 guard: empty/whitespace query returns nothing
        if not query or not query.strip():
            return []
        
        #2 build query params for TMDB /search/movie
        params: Dict[str, Any] = {
            "query": query.strip(),
            "language": language,
            "include_adult": str(include_adult).lower(),
            "page": 1,
        }
        if year is not None:
            params["year"] = year

        #3 call TMDB
        data = self._get("/search/movie", **params)
        #4 take up to limit results
        results = data.get("results", [])[:grab_limit]
        #5 normalize movie dicts
        return [self._normalize_movie_summary(n) for n in results]


    def get_similar_movies(self, movie_id: int, grab_limit: int = 20, language: str = "en-US"):
        # TODO: implement similar here (or put pass for now)
        if movie_id is None:
            return []
        
        #call TMDB /movie/{id}/similar
        data = self._get(f"/movie/{movie_id}/similar", language=language, page=1)
        #only get limit number of results
        results = data.get("results", [])[:grab_limit]
        #normalize movie dicts
        return [self._normalize_movie_summary(m) for m in results]


    def get_genre_map(self, language: str = "en-US") ->dict[str, int]:
        data = self._get("/genre/movie/list", language=language)
        genres = data.get("genres", [])
        return {g["name"]: g["id"] for g in genres}
    
    def search_person(self, name:str, grab_limit: int = 1, language: str = "en-US"):
        if not name or not name.strip():
            return []
        
        data = self._get("/search/person", query=name.strip(), language=language, page =1)
        results = data.get("results", [])[:grab_limit]
        return [{"id": p.get("id"), "name": p.get("name") or ""} for p in results]

    def get_person_movie_credits(self, person_id: int, language: str = "en-US"):
        if not person_id:
            return []
        data = self._get(f"/person/{person_id}/movie_credits", language=language)
        credits = data.get("cast", [])
        return [self._normalize_movie_summary(m) for m in credits]
    
    