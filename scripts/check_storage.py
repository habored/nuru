
"""C4.1/C4.2 (eval.md) — Aucun stockage persistant ni traceur.

Règle : aucun usage de localStorage, sessionStorage ou document.cookie dans les
HTML construits (_site) ni dans les JS du projet (app.js, site.js). Les choix de
recherche doivent rester en mémoire de page. Échec avec fichier:ligne et pattern
détecté.

Exécutable seul : python scripts/check_storage.py
"""
import check_common as common

STORAGE_PATTERNS = ["localStorage", "sessionStorage", "document.cookie"]


def run():
    files = list(common.ROOT.glob("*.js")) + list(common.SITE.glob("*.html"))
    failures = common.scan_patterns(files, STORAGE_PATTERNS)
    return common.make_result(
        "C4.1/C4.2", "Aucun stockage persistant ni traceur", failures,
        f"{len(files)} fichier(s) analysé(s)",
    )


if __name__ == "__main__":
    common.run_standalone(run())
