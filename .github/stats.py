"""Genera las tarjetas de estadísticas del perfil (assets/stats/*.svg).

Usa solo la librería estándar. Si la API falla, el script termina con error
y se quedan las tarjetas de la semana anterior.
"""
import json
import os
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

USER = "luisllamasbinaburo"
OUT = Path(__file__).resolve().parent.parent / "assets" / "stats"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
# Fondo oscuro siempre, como la cabecera: se ve bien en los dos temas de GitHub
THEME = {"bg": "#12131c", "title": "#c084fc", "text": "#e6edf3", "muted": "#9198a1"}
QUERY = """
query($user: String!, $cursor: String) {
  user(login: $user) {
    createdAt
    followers { totalCount }
    contributionsCollection { contributionCalendar { totalContributions } }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { stargazerCount languages(first: 10) { edges { size node { name color } } } }
    }
  }
}"""


def fetch(cursor=None):
    body = json.dumps({"query": QUERY, "variables": {"user": USER, "cursor": cursor}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        body,
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]["user"]


def collect():
    stars, weights, colors, cursor = 0, Counter(), {}, None
    while True:
        user = fetch(cursor)
        repos = user["repositories"]
        for repo in repos["nodes"]:
            stars += repo["stargazerCount"]
            # Cada repositorio pesa lo mismo. Sumando bytes mandarían las imágenes
            # y fuentes que algunos proyectos llevan dentro como código C.
            repo_size = sum(edge["size"] for edge in repo["languages"]["edges"])
            for edge in repo["languages"]["edges"]:
                name = edge["node"]["name"]
                weights[name] += edge["size"] / repo_size
                colors[name] = edge["node"]["color"] or "#8b949e"
        if not repos["pageInfo"]["hasNextPage"]:
            break
        cursor = repos["pageInfo"]["endCursor"]
    figures = [
        ("Estrellas", stars),
        ("Seguidores", user["followers"]["totalCount"]),
        ("Repositorios propios", repos["totalCount"]),
        ("Contribuciones en el último año", user["contributionsCollection"]["contributionCalendar"]["totalContributions"]),
        ("En GitHub desde", user["createdAt"][:4]),
    ]
    total = sum(weights.values())
    languages = [(name, weight / total, colors[name]) for name, weight in weights.most_common(8)]
    return figures, languages


def card(title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="410" height="205" viewBox="0 0 410 205" role="img" aria-label="{title}">'
        f'<rect width="410" height="205" rx="10" fill="{THEME["bg"]}"/><g font-family="{FONT}" font-size="14">'
        f'<text x="24" y="37" font-size="17" font-weight="600" fill="{THEME["title"]}">{title}</text>{body}</g></svg>\n'
    )


def number(value):
    return f"{value:,}".replace(",", ".") if isinstance(value, int) else value


def figures_body(figures):
    return "".join(
        f'<text x="24" y="{71 + i * 27}" fill="{THEME["muted"]}">{label}</text>'
        f'<text x="386" y="{71 + i * 27}" text-anchor="end" font-weight="600" fill="{THEME["text"]}">{number(value)}</text>'
        for i, (label, value) in enumerate(figures)
    )


def languages_body(languages):
    shown = sum(share for _, share, _ in languages)
    x, bar, legend = 24.0, "", ""
    for i, (name, share, color) in enumerate(languages):
        width = 362 * share / shown
        bar += f'<rect x="{x:.2f}" y="54" width="{width:.2f}" height="10" fill="{color}"/>'
        x += width
        left, top = 24 + (i % 2) * 190, 94 + (i // 2) * 28
        percent = f"{share * 100:.1f}".replace(".", ",")
        legend += (
            f'<circle cx="{left + 5}" cy="{top - 5}" r="5" fill="{color}" stroke="{THEME["muted"]}" stroke-width="0.75"/>'
            f'<text x="{left + 18}" y="{top}" fill="{THEME["text"]}">{escape(name)} '
            f'<tspan fill="{THEME["muted"]}">{percent} %</tspan></text>'
        )
    return f'<clipPath id="bar"><rect x="24" y="54" width="362" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">{bar}</g>{legend}'


def main():
    figures, languages = collect()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "github.svg").write_text(card("Mis estadísticas", figures_body(figures)), encoding="utf-8")
    (OUT / "lenguajes.svg").write_text(card("Lenguajes de mis repositorios", languages_body(languages)), encoding="utf-8")


if __name__ == "__main__":
    main()
