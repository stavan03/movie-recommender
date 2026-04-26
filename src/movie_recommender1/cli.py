import typer
from rich import print
import os
from dotenv import load_dotenv
from movie_recommender1.tmdb import TMDBClient
from typing import List, Tuple, Optional


# Load environment variables from .env file
load_dotenv()

tmdb_key = os.getenv("TMDB_API_KEY")

# create a Typer app
app = typer.Typer()

@app.command()
def hello(name: str = "world"):
    """Say hello to someone."""
    print(f"[bold green]Hello, {name}![/bold green] 👋")
    print(f"TMDB key loaded? {bool(os.getenv('TMDB_API_KEY'))}")



def collect_items(prompt: str, max_items: int) -> list[str]:
    items: list[str]=[]
    for i in range(max_items):
        raw_item = input(f"{prompt} ({i+1}/{max_items}): ").strip()
        if raw_item == "":
            break

        if raw_item.lower() in (x.lower() for x in items):
            print(f"[bold yellow]You already entered '{raw_item}'. Skipping.[/bold yellow]")
            continue

        items.append(raw_item)
    return items



def pretty_print_movies(movies, limit = 10):
    for m in movies[:limit]:
        title = m.get("title", "???")
        year = m.get("year") or "????"
        movid = m.get("id")
        print(f"• {title} ({year}) [id={movid}]")

# collect user preferences (movies, genres, actors)
@app.command()
def collect():
    print("[bold blue]Tell me your movie preferences![/bold blue] 🎬")
    print("Press Enter without typing anything to finish.")
    movies = collect_items("Enter one of your favorite movies", 10)
    genres = collect_items("Enter one of your favorite genres", 5)
    actors = collect_items("Enter one of your favorite actors/actresses", 5)
    print("\n[bold green]Your favorites:[/bold green]")
    print(f"Movies: {movies}")
    print(f"Genres: {genres}")
    print(f"Actors/Actresses: {actors}")

    print("\n[bold cyan]Looking up your movies on TMDB...[/bold cyan]")
    resolved = resolve_titles_to_tmdb(movies)
    print("\n[bold green]Resolved Titles:[/bold green]")
    for user_title, tmdb_id, chosen_title, year in resolved:
        if tmdb_id is None:
            print(f"[bold red]Could not find '{user_title}' on TMDB.[/bold red]")
        else:
            print(f" {user_title}, (TMDB ID: {tmdb_id}, Title: {chosen_title}, Year: {year})")
   
   #print similar movies for each resolved movie
    print("\n[bold cyan]Fetching similar movies...[/bold cyan]")

    print("[bold cyan]Building actor ∩ genre pool...[/bold cyan]")
    pool = build_candidate_pool(resolved, user_genres=genres, user_actors=actors, grab_limit=10)
    from movie_recommender1.tmdb import TMDBClient
    client = TMDBClient()
    genre_map = client.get_genre_map()
    wanted_genre_ids = {genre_map[g] for g in genres if g in genre_map}
    scored = sorted(
        pool,
        key = lambda it: score_item(it, wanted_genre_ids),
        reverse = True,

    )
    print("\n[bold green]Top Recommendations:[/bold green]")
    for idx, item in enumerate(scored[:10], start=1):
        m = item["movie"]
        reasons = ", ".join(item["reasons"])
        pct = round(score_item(item, wanted_genre_ids) * 100)
        print(f"{idx}. {m['title']} ({m.get('year') or '????'}) — score = {pct}/100 — {reasons}")

    '''print(f"Pool size: {len(pool)} — showing a few:")
    for item in pool[:5]:
        m = item["movie"]
        print(f"• {m['title']} ({m.get('year') or '????'}) — reasons: {', '.join(item['reasons'])}")
'''
    from movie_recommender1.tmdb import TMDBClient
    client = TMDBClient()

    for user_title, tmdb_id, chosen_title, year in resolved:
        if tmdb_id is None:
            continue
        similars = client.get_similar_movies(tmdb_id, grab_limit=5)
        print(f"\nOther movies similar to {chosen_title}:")
        pretty_print_movies(similars, limit=5)

        '''print("\n[bold cyan]Building candidate pool from (similars + actor ∩ genre)...[/bold cyan]")
        pool = build_candidate_pool(resolved, user_genres=genres, user_actors=actors, grab_limit=10)
        print(f"Pool size: {len(pool)} - showing a few:")
        
        for item in pool[:5]:
            m = item["movie"]
            title = m.get("title", "???")
            year = m.get("year") or "????"
            print(f"• {title} ({year})  – reasons: {', '.join(item['reasons'])}")'''

        






def resolve_titles_to_tmdb(titles: List[str]) -> List[Tuple[str, Optional[int], Optional[str], Optional[int]]]:
    client = TMDBClient()
    resolved: List[Tuple[str, Optional[int], Optional[str], Optional[int]]] = []

    for title in titles:  # each movie in the user input list
        results = client.search_movie_titles(title, grab_limit=1)  # results is a list of dicts, each dict is a movie, and we only want the first result, even if user inputs 2 of the same name


        if results:
            r = results[0]
            resolved.append((title, r["id"], r["title"], r["year"]))
        else:
            resolved.append((title, None, None, None))

    return resolved

def build_candidate_pool(resolved, user_genres: list[str], user_actors: list[str], grab_limit=20):
    from movie_recommender1.tmdb import TMDBClient
    client = TMDBClient()
    candidates: dict[int, dict] = {}

    #tmdb similars
    for user_title, tmdb_id, chosen_title, year in resolved:
        if tmdb_id is None:
            continue
        similars = client.get_similar_movies(tmdb_id, grab_limit=grab_limit)
        for m in similars:
            mid = m["id"]
            if mid not in candidates:
                candidates[mid] = {"movie": m, "reasons": []}
            candidates[mid]["reasons"].append(f"Similar to '{chosen_title}'")


    # actor + genre based candidates
    genre_map = client.get_genre_map()
    wanted_genre_ids = {genre_map[g] for g in user_genres if g in genre_map}
    if not wanted_genre_ids:
        return list(candidates.values())
    
    for actor_name in user_actors:
        persons = client.search_person(actor_name, grab_limit =1)
        if not persons:
            continue
        pid = persons[0]["id"]
        pname = persons[0]["name"]

        credits = client.get_person_movie_credits(pid)
        for m in credits:
            mids =set(m.get("genre_ids", []))
            if not (mids & wanted_genre_ids):
                continue
            mid = m["id"]
            if mid not in candidates:
                candidates[mid] = {"movie": m, "reasons": []}
            
            matched_names = [name for name, gid in genre_map.items() if gid in (mids & wanted_genre_ids)]
            reason = f"{pname} + {', '.join(matched_names) if matched_names else 'genre match'}"
            candidates[mid]["reasons"].append(reason)


    return list(candidates.values())

def score_item(item, wanted_genre_ids: set[int]) -> float:
    m = item["movie"]
    gids = set(m.get("genre_ids", []))
    genre_overlap = len(gids & wanted_genre_ids) / max(1, len(wanted_genre_ids))
    quality = (m.get("vote_average") or 0) / 10.0
    popularity = min((m.get("popularity") or 0) / 100.0, 1.0)
    return 0.6 * genre_overlap + 0.3 * quality + 0.1 * popularity



if __name__ == "__main__":
    app()



