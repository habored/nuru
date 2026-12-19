
"""C2.2 (eval.md) — Fraîcheur des dates et citations sourcées.

Règles :
- legal.html doit contenir « Dernière mise à jour : AAAA-MM-JJ » (balisage
  toléré entre le libellé et la date) et cette date doit avoir moins de
  MAX_DATE_AGE_DAYS jours ; une date future est aussi rejetée ;
- chaque citation (<cite>) du site doit contenir un lien vers la source
  (<a href>) ;
- REQUIRE_CITATION_YEAR : exiger aussi une année de publication dans chaque
  citation (désactivé par défaut pour éviter les faux positifs sur les
  ressources web sans date, comme les questions écrites ou les articles de
  presse ; la fraîcheur des dates est alors contrôlée via legal.html).

Exécutable seul : python scripts/check_dates.py
"""
import re
from datetime import date

import check_common as common

MAX_DATE_AGE_DAYS = 365  # C2.2 : fraîcheur maximale de la date de mise à jour
REQUIRE_CITATION_YEAR = False  # passer à True pour exiger une année dans chaque citation


def run():
    failures = []

    legal = common.SITE / "legal.html"
    if not legal.exists():
        failures.append("legal.html : page absente du build")
    else:
        text = legal.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"Dernière mise à jour.*?(\d{4}-\d{2}-\d{2})", text, re.DOTALL)
        if not match:
            failures.append("legal.html : mention « Dernière mise à jour : AAAA-MM-JJ » absente")
        else:
            updated = date.fromisoformat(match.group(1))
            age = (date.today() - updated).days
            if age < 0:
                failures.append(f"legal.html : date de mise à jour dans le futur ({updated})")
            elif age > MAX_DATE_AGE_DAYS:
                failures.append(
                    f"legal.html : dernière mise à jour du {updated} ({age} jours, max {MAX_DATE_AGE_DAYS})"
                )

    citations = 0
    for page in sorted(common.SITE.glob("*.html")):
        text = page.read_text(encoding="utf-8", errors="replace")
        for cite in re.findall(r"<cite\b.*?</cite>", text, re.DOTALL):
            citations += 1
            if not re.search(r"<a\b[^>]*\bhref=", cite):
                failures.append(f"{page.name} : citation sans lien vers la source : {cite.strip()[:90]}…")
            if REQUIRE_CITATION_YEAR and not re.search(r"\b(?:19|20)\d{2}\b", cite):
                failures.append(f"{page.name} : citation sans année de publication : {cite.strip()[:90]}…")

    return common.make_result(
        "C2.2", f"Fraîcheur des dates (max {MAX_DATE_AGE_DAYS} jours) et citations sourcées",
        failures, f"{citations} citation(s) analysée(s)",
    )


if __name__ == "__main__":
    common.run_standalone(run())
