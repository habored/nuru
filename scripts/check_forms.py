
"""C1.4 (eval.md) — Formulaires limités à cinq questions.

Règle : chaque <form> du site construit (_site) doit contenir au plus
MAX_QUESTIONS champs (input non caché, select, textarea). Échec avec le nom du
formulaire, son nombre de champs et la liste des champs en cause.

Exécutable seul : python scripts/check_forms.py
"""
import check_common as common

MAX_QUESTIONS = 5  # C1.4 : 5 questions maximum par formulaire


def run():
    failures = []
    total = 0
    for page in sorted(common.SITE.glob("*.html")):
        for form in common.parse_page(page).forms:
            total += 1
            count = len(form["fields"])
            if count > MAX_QUESTIONS:
                failures.append(
                    f"{page.name} — formulaire #{form['id']} : {count} questions (> {MAX_QUESTIONS}) : "
                    + ", ".join(form["fields"])
                )
    return common.make_result(
        "C1.4", f"Formulaires limités à {MAX_QUESTIONS} questions", failures,
        f"{total} formulaire(s) analysé(s)",
    )


if __name__ == "__main__":
    common.run_standalone(run())
