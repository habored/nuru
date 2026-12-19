
"""main_checker.py — pilote toutes les vérifications qualité au build.

Principe (comme scripts/check_links.py) : chaque test (check_*.py) retourne un
résultat détaillé ; main_checker agrège les résultats, affiche le rapport complet
et bloque en fin de parcours : code retour 1 si au moins un contrôle échoue,
0 si tous sont passés.

Usage :
    python scripts/main_checker.py            # vérifie le _site existant
    python scripts/main_checker.py --build    # build Jekyll puis tous les tests
    python scripts/main_checker.py --no-links # sans le contrôle des liens internes (C6.1)

Tests pilotés : check_navigation (C1.3), check_forms (C1.4), check_dates (C2.2),
check_storage (C4.1/C4.2), check_injection (C4.5), check_api (C3.2), et le
contrôle de liens internes existant (C6.1, via scripts/check_links.py).
Chaque test est aussi exécutable seul pour le débogage :
    python scripts/check_dates.py
"""
import argparse
import subprocess
import sys

import check_api
import check_common as common
import check_dates
import check_forms
import check_injection
import check_navigation
import check_storage

CHECKS = [check_navigation, check_forms, check_dates, check_storage, check_injection, check_api]


def run_build():
    """Lance le build Jekyll depuis Python.

    Sous Windows, `bash -lc` résout vers WSL et non Git Bash ; on utilise donc
    « ruby -S jekyll » (équivalent natif de la commande `jekyll build`), avec
    repli sur le bash de Git Bash si Ruby est introuvable.
    """
    import shutil

    ruby = shutil.which("ruby")
    if ruby:
        command = [ruby, "-S", "jekyll", "build", "--destination", "_site"]
    else:
        command = ["C:/Program Files/Git/bin/bash.exe", "-lc", "jekyll build --destination _site"]
    # check=False : le code retour est traité manuellement ci-dessous pour
    # produire le rapport d'erreurs détaillé (check=True lèverait une exception).
    proc = subprocess.run(command, cwd=common.ROOT, capture_output=True, text=True, errors="replace", check=False)
    if proc.returncode != 0:
        print("=== Build Jekyll échoué ===")
        print((proc.stdout + proc.stderr)[-3000:])
        sys.exit(1)


def check_internal_links():
    """C6.1 : réutilise le contrôle de liens internes existant."""
    script = common.ROOT / "scripts" / "check_links.py"
    if not script.exists():
        return common.make_result("C6.1", "Liens internes", ["scripts/check_links.py introuvable"])
    # check=False : le code retour est traité manuellement pour produire le
    # résultat détaillé du test C6.1 (check=True lèverait CalledProcessError).
    proc = subprocess.run(
        [sys.executable, str(script), "--check-internal"],
        cwd=common.ROOT, capture_output=True, text=True, errors="replace", check=False,
    )
    if proc.returncode != 0:
        output = (proc.stdout + proc.stderr).strip().splitlines()
        return common.make_result("C6.1", "Liens internes", ["check_links.py a échoué : " + " | ".join(output[-5:])])
    last = (proc.stdout.strip().splitlines() or [""])[-1]
    return common.make_result("C6.1", "Liens internes", [], last)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8") # type: ignore
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8") # type: ignore

    parser = argparse.ArgumentParser(description="Pilote les vérifications qualité automatiques au build.")
    parser.add_argument("--build", action="store_true",
                        help="lance d'abord « jekyll build --destination _site »")
    parser.add_argument("--no-links", action="store_true",
                        help="ne pas lancer le contrôle des liens internes (C6.1), géré séparément")
    args = parser.parse_args()

    if args.build:
        run_build()
    if not common.SITE.is_dir():
        print(f"Répertoire {common.SITE} introuvable : lance d'abord un build Jekyll.")
        sys.exit(2)

    results = [module.run() for module in CHECKS]
    if not args.no_links:
        results.append(check_internal_links())

    print("=== Rapport des vérifications qualité ===")
    total_failures = 0
    for result in results:
        if result["failures"]:
            total_failures += len(result["failures"])
            print(f"[ÉCHEC] {result['id']} — {result['label']}")
            for failure in result["failures"]:
                print(f"    - {failure}")
        else:
            suffix = f" — {result['info']}" if result["info"] else ""
            print(f"[OK] {result['id']} — {result['label']}{suffix}")

    if total_failures:
        print(f"=== {total_failures} erreur(s) : le build est BLOQUÉ ===")
        sys.exit(1)
    print("=== Toutes les vérifications sont passées : build validé ===")
    sys.exit(0)


if __name__ == "__main__":
    main()
