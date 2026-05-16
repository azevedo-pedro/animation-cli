#!/usr/bin/env python3
"""
animation-cli — Interactive CLI for downloading anime from animesdigital.org.

Usage:
    python3 main.py
"""

import sys
from pathlib import Path

# Bootstrap: install deps before importing them
from crawler import check_and_install_deps, DOWNLOADS_DIR
check_and_install_deps()

import questionary
from questionary import Style

from crawler import run_download
from search import search_anime


STYLE = Style([
    ("qmark", "fg:#00bfff bold"),
    ("question", "bold"),
    ("answer", "fg:#00ff99 bold"),
    ("pointer", "fg:#00bfff bold"),
    ("highlighted", "fg:#00bfff bold"),
    ("selected", "fg:#00ff99"),
    ("separator", "fg:#444444"),
    ("instruction", "fg:#888888"),
])


def print_header():
    print("\n" + "─" * 40)
    print("  Animation CLI")
    print(f"  Downloads: {DOWNLOADS_DIR}")
    print("─" * 40 + "\n")


def flow_download_by_url():
    url = questionary.text(
        "Cole o URL da série ou episódio:",
        style=STYLE,
    ).ask()

    if not url or not url.strip():
        return

    url = url.strip()
    ep_choice = questionary.select(
        "O que baixar?",
        choices=["Todos os episódios", "Episódio específico"],
        style=STYLE,
    ).ask()

    episode = None
    if ep_choice == "Episódio específico":
        ep_str = questionary.text("Número do episódio:", style=STYLE).ask()
        try:
            episode = int(ep_str.strip())
        except (ValueError, AttributeError):
            print("[erro] Número de episódio inválido.")
            return

    print()
    ok = run_download(url, episode=episode)
    if ok:
        print(f"\n[concluído] Arquivos salvos em: {DOWNLOADS_DIR}")
    else:
        print("\n[falhou] Nenhum arquivo foi baixado.")


def flow_search():
    query = questionary.text("Buscar anime:", style=STYLE).ask()
    if not query or not query.strip():
        return

    print(f"\n[busca] Procurando por '{query.strip()}'...")
    results = search_anime(query.strip())

    if not results:
        print("[busca] Nenhum resultado encontrado.")
        return

    choices = [r["title"] for r in results] + ["← Voltar"]

    selected_title = questionary.select(
        f"Resultados ({len(results)} encontrados):",
        choices=choices,
        style=STYLE,
    ).ask()

    if selected_title == "← Voltar" or selected_title is None:
        return

    anime = next(r for r in results if r["title"] == selected_title)

    action = questionary.select(
        f"Baixar '{anime['title']}':",
        choices=["Todos os episódios", "Episódio específico", "← Voltar"],
        style=STYLE,
    ).ask()

    if action == "← Voltar" or action is None:
        return

    episode = None
    if action == "Episódio específico":
        ep_str = questionary.text("Número do episódio:", style=STYLE).ask()
        try:
            episode = int(ep_str.strip())
        except (ValueError, AttributeError):
            print("[erro] Número de episódio inválido.")
            return

    print()
    ok = run_download(anime["url"], episode=episode)
    if ok:
        print(f"\n[concluído] Arquivos salvos em: {DOWNLOADS_DIR}")
    else:
        print("\n[falhou] Nenhum arquivo foi baixado.")


def main():
    print_header()

    while True:
        action = questionary.select(
            "O que deseja fazer?",
            choices=[
                "Baixar via link",
                "Buscar anime",
                "Sair",
            ],
            style=STYLE,
        ).ask()

        if action is None or action == "Sair":
            print("\nAté mais!\n")
            sys.exit(0)

        print()

        if action == "Baixar via link":
            flow_download_by_url()
        elif action == "Buscar anime":
            flow_search()

        print()


if __name__ == "__main__":
    main()
