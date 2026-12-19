
"""C4.5 (eval.md) — Insertion du contenu distant en texte uniquement.

Règle : les JS du projet ne doivent pas utiliser innerHTML, insertAdjacentHTML
ou document.write ; les contenus distants (API, liens) sont insérés via
textContent, sans interprétation HTML. Échec avec fichier:ligne et pattern
détecté.

Exécutable seul : python scripts/check_injection.py
"""
import check_common as common

INJECTION_PATTERNS = ["innerHTML", "insertAdjacentHTML", "document.write"]


def run():
    files = list(common.ROOT.glob("*.js"))
    failures = common.scan_patterns(files, INJECTION_PATTERNS)
    return common.make_result(
        "C4.5", "Insertion du contenu distant en texte uniquement", failures,
        f"{len(files)} fichier(s) analysé(s)",
    )


if __name__ == "__main__":
    common.run_standalone(run())
