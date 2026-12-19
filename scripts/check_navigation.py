
"""C1.3 (eval.md) — Profondeur de navigation limitée.

Règle : depuis la page index, chaque page du site doit être atteignable en au
plus MAX_STEPS étapes de liens internes (graphe construit sur _site, y compris
site_map.html). Échec si une page est inaccessible ou si sa profondeur dépasse
MAX_STEPS ; le rapport indique le chemin exact de la page fautive.

Exécutable seul : python scripts/check_navigation.py
"""
from collections import deque

import check_common as common

MAX_STEPS = 5  # C1.3 : 5 étapes maximum depuis l'index


def run():
    pages = {p.name: common.parse_page(p) for p in sorted(common.SITE.glob("*.html"))}
    graph = {}
    for name, parser in pages.items():
        targets = set()
        for href in parser.links:
            target = common.internal_target(href)
            if target and target in pages and target != name:
                targets.add(target)
        graph[name] = targets

    depth = {"index.html": 0}
    previous = {}
    queue = deque(["index.html"])
    while queue:
        current = queue.popleft()
        for nxt in sorted(graph.get(current, ())):
            if nxt not in depth:
                depth[nxt] = depth[current] + 1
                previous[nxt] = current
                queue.append(nxt)

    failures = []
    for name in sorted(pages):
        if name not in depth:
            failures.append(f"{name} : page inaccessible depuis l'index (aucun chemin de liens internes)")
        elif depth[name] > MAX_STEPS:
            path = []
            node = name
            while node in previous:
                path.append(node)
                node = previous[node]
            path.append("index.html")
            failures.append(
                f"{name} : atteint en {depth[name]} étapes (> {MAX_STEPS}) — "
                + " → ".join(reversed(path))
            )
    max_depth = max(depth.values()) if depth else 0
    return common.make_result(
        "C1.3", f"Profondeur de navigation (max {MAX_STEPS} étapes)", failures,
        f"{len(pages)} pages, profondeur maximale constatée : {max_depth}",
    )


if __name__ == "__main__":
    common.run_standalone(run())
