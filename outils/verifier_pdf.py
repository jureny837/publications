#!/usr/bin/env python3
"""Vérifie qu'un PDF produit par md2pdf.sh contient bien son document source.

Usage : python3 outils/verifier_pdf.py <source.md> <document.pdf>
Contrôles : au moins une page, le titre « # » présent, et le début de la
dernière ligne de texte du Markdown présent (preuve que rien n'a été coupé).
Code de sortie 0 si tout est bon, 1 sinon.
"""
import re
import subprocess
import sys
import unicodedata


def normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFC", texte)
    texte = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", texte)  # liens Markdown -> texte
    texte = re.sub(r"[*_>#|`]", " ", texte)
    texte = texte.replace("­", "")
    return re.sub(r"\s+", " ", texte).strip().lower()


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    md_path, pdf_path = sys.argv[1], sys.argv[2]
    md = open(md_path, encoding="utf-8").read()

    pages = subprocess.run(["pdfinfo", pdf_path], capture_output=True, text=True)
    m = re.search(r"^Pages:\s+(\d+)", pages.stdout, re.M)
    nb_pages = int(m.group(1)) if m else 0

    texte_pdf = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", pdf_path, "-"], capture_output=True, text=True
    ).stdout
    pdf_norm = normaliser(texte_pdf)

    titre = next((l[2:] for l in md.splitlines() if l.startswith("# ")), "")
    derniere = next((l for l in reversed(md.splitlines()) if l.strip()), "")
    debut_derniere = " ".join(normaliser(derniere).split()[:6])

    erreurs = []
    if nb_pages < 1:
        erreurs.append("aucune page")
    if not titre or normaliser(titre) not in pdf_norm:
        erreurs.append(f"titre absent : {titre!r}")
    if not debut_derniere or debut_derniere not in pdf_norm:
        erreurs.append(f"dernière ligne absente : {debut_derniere!r}")

    if erreurs:
        print(f"ÉCHEC {pdf_path} : " + "; ".join(erreurs))
        return 1
    print(f"OK {pdf_path} : {nb_pages} pages, titre et dernière ligne présents")
    return 0


if __name__ == "__main__":
    sys.exit(main())
