#!/usr/bin/env python3
"""Send the GitHub Actions quality-and-link-check report through SMTP.

Lit les rapports produits par le workflow (liens internes, liens externes,
vérifications qualité) et les envoie par courriel au propriétaire du projet.
Configuration par variables d'environnement / secrets GitHub :
SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, MAIL_FROM, MAIL_TO.
Codes retour des contrôles : INTERNAL_LINKS_EXIT_CODE, EXTERNAL_LINKS_EXIT_CODE,
QUALITY_EXIT_CODE. Contexte : GITHUB_REPOSITORY, REPORT_RUN_URL.
"""

import os
import smtplib
import ssl
import sys
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def required_setting(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Required GitHub Actions secret is missing: {name}")
    return value


def report_section(title, filename, exit_code):
    if exit_code == "0":
        outcome = "réussi"
    elif exit_code:
        outcome = f"échec (code {exit_code})"
    else:
        outcome = "non exécuté ou interrompu avant le contrôle"

    report_path = ROOT / filename
    if not report_path.is_file():
        return (
            f"{title} : {outcome}\n"
            "Rapport indisponible : le contrôle n'a pas produit de fichier.\n"
        )

    report = report_path.read_text(encoding="utf-8").strip()
    if not report:
        report = "Aucun détail n'a été produit."
    return f"{title} : {outcome}\n\n{report}\n"


def send_report():
    host = required_setting("SMTP_HOST")
    port = int(required_setting("SMTP_PORT"))
    if not 1 <= port <= 65535:
        raise ValueError("SMTP_PORT must be between 1 and 65535")

    username = required_setting("SMTP_USERNAME")
    password = required_setting("SMTP_PASSWORD")
    sender = required_setting("MAIL_FROM")
    recipient = required_setting("MAIL_TO")
    if any("\r" in address or "\n" in address for address in (sender, recipient)):
        raise ValueError("MAIL_FROM and MAIL_TO must not contain line breaks")

    repository = os.environ.get("GITHUB_REPOSITORY", "repository")
    run_url = os.environ.get("REPORT_RUN_URL", "")
    internal_exit_code = os.environ.get("INTERNAL_LINKS_EXIT_CODE", "")
    external_exit_code = os.environ.get("EXTERNAL_LINKS_EXIT_CODE", "")
    quality_exit_code = os.environ.get("QUALITY_EXIT_CODE", "")

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Date"] = formatdate(localtime=True)
    message["Subject"] = f"Rapport de contrôle qualité et des liens — {repository}"
    message.set_content(
        "\n".join(
            (
                f"Rapport GitHub Actions généré le {datetime.now(UTC).isoformat(timespec='minutes')}.",
                f"Dépôt : {repository}",
                f"Exécution : {run_url or 'non disponible'}",
                "",
                report_section(
                    "Liens internes",
                    "internal-link-report.txt",
                    internal_exit_code,
                ),
                report_section(
                    "Liens externes",
                    "external-link-report.txt",
                    external_exit_code,
                ),
                report_section(
                    "Vérifications qualité",
                    "quality-report.txt",
                    quality_exit_code,
                ),
            )
        )
    )

    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(
            host, port, timeout=30, context=context
        ) as server:
            server.login(username, password)
            refused = server.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(username, password)
            refused = server.send_message(message)

    if refused:
        raise smtplib.SMTPRecipientsRefused(refused)

    print("Quality-and-link-check report sent.")


if __name__ == "__main__":
    try:
        send_report()
    except (OSError, ValueError, smtplib.SMTPException) as error:
        print(
            f"Unable to send quality-and-link-check report ({type(error).__name__}).",
            file=sys.stderr,
        )
        raise SystemExit(1) from error
