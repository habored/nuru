
"""C3.2 (eval.md) — Requêtes API bornées.

Règle : app.js doit conserver les paramètres page_size et columns dans
buildApiUrl (volume de résultats limité et colonnes demandées). Échec si l'un
des deux paramètres a disparu du code.

Exécutable seul : python scripts/check_api.py
"""
import check_common as common


def run():
    app_js = common.ROOT / "app.js"
    failures = []
    if not app_js.exists():
        failures.append("app.js : fichier absent")
    else:
        text = app_js.read_text(encoding="utf-8", errors="replace")
        for param in ("page_size", "columns"):
            if param not in text:
                failures.append(
                    f"app.js : paramètre « {param} » absent de buildApiUrl (volume de résultats non borné)"
                )
    return common.make_result("C3.2", "Requêtes API bornées (page_size et columns)", failures)


if __name__ == "__main__":
    common.run_standalone(run())
