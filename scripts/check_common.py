"""Fonctions partagées par les tests qualité automatiques.

Chemins du projet, parsing HTML des pages construites (_site), résolution des
liens internes et recherche de patterns dans les fichiers. Chaque test
(check_*.py) importe ces helpers et expose sa propre fonction run().
"""
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"

# Sortie console en UTF-8 pour un affichage correct des accents, y compris
# lorsque chaque test est exécuté seul (python scripts/check_*.py).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8") # type: ignore
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8") # type: ignore


class PageParser(HTMLParser):
    """Collecte les liens internes et les formulaires d'une page."""

    def __init__(self):
        super().__init__()
        self.links = []          # href bruts
        self.forms = []          # listes de champs par formulaire
        self._current_form = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "form":
            self._current_form = {"id": a.get("id", "(sans id)"), "fields": []}
        elif tag in ("input", "select", "textarea") and self._current_form is not None and (tag != "input" or a.get("type", "text") != "hidden"):
                name = a.get("name") or a.get("id") or tag
                self._current_form["fields"].append(name)

    def handle_endtag(self, tag):
        if tag == "form" and self._current_form is not None:
            self.forms.append(self._current_form)
            self._current_form = None


def parse_page(path):
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    return parser


def internal_target(href):
    """Convertit un href interne en nom de page (_site), ou None si externe/ancre."""
    if not href or href.startswith(("http://", "https://", "tel:", "mailto:", "#")):
        return None
    href = href.removeprefix("./")
    if href in ("", "index.html"):
        return "index.html"
    href = href.split("#")[0]
    return href if href.endswith(".html") else None


def scan_patterns(files, patterns):
    """Retourne la liste des occurrences « fichier:ligne : pattern » trouvées."""
    failures = []
    for file in files:
        if not file.exists():
            continue
        for lineno, line in enumerate(file.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for pattern in patterns:
                if pattern in line:
                    failures.append(f"{file.name}:{lineno} : {pattern} détecté")
    return failures


def make_result(check_id, label, failures, info=""):
    return {"id": check_id, "label": label, "failures": failures, "info": info}


def run_standalone(result):
    """Exécution autonome d'un test : affiche son résultat et son code retour."""
    if result["failures"]:
        print(f"[ÉCHEC] {result['id']} — {result['label']}")
        for failure in result["failures"]:
            print(f"    - {failure}")
        sys.exit(1)
    suffix = f" — {result['info']}" if result["info"] else ""
    print(f"[OK] {result['id']} — {result['label']}{suffix}")
    sys.exit(0)
