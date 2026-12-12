#!/usr/bin/env python3
"""Construit le PDF « style présentation » d'un guide bio à partir de son Markdown.

Usage : python3 outils/theme-guides/construire.py <guide.md> <sortie.pdf>

Le Markdown reste la seule source : ce script ne réécrit aucun texte du guide. Il
l'habille (page couverture, bandeaux de couleur par catégorie, icônes d'aliments,
pastilles, vue d'ensemble, frise du journal) en format lettre paysage, puis vérifie
que chaque titre, chaque aliment et la dernière source du Markdown se retrouvent
dans la page avant d'imprimer le PDF avec Chrome sans affichage.

Dépendances : pandoc, Chrome ou Chromium, Python 3 avec BeautifulSoup (bs4).
Code de sortie 0 si tout est bon, 1 sinon.
"""
import base64
import copy
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag

ICI = Path(__file__).resolve().parent
ICONES_ALIMENTS = ICI / "icones" / "aliments"
ICONES_UI = ICI / "icones" / "ui"
POLICES = ICI / "polices"

COULEURS_ALIMENTS = ["c-rouge", "c-ambre", "c-vert"]
COULEURS_FL = ["c-rouge", "c-orange", "c-ambre", "c-vert"]
ICONES_CAT_ALIMENTS = ["shield-alert", "badge-dollar-sign", "circle-check-big"]
ICONES_CAT_FL = ["octagon-alert", "triangle-alert", "scale", "circle-check-big"]

COUVERTURE = {
    "aliments": ("leaf-fluttering-in-wind", ["sheaf-of-rice", "honey-pot", "teacup-without-handle", "olive",
                                             "chocolate-bar", "fish", "egg", "beans", "herb"]),
    "fl": ("seedling", ["strawberry", "red-apple", "carrot", "broccoli", "grapes", "leafy-green",
                        "tomato", "blueberries", "peach"]),
}


# ---------- Outils ----------

def normaliser(texte: str) -> str:
    texte = texte.replace("œ", "oe").replace("Œ", "OE").replace("’", "'")
    texte = unicodedata.normalize("NFD", texte)
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", texte).strip().lower()


def uri_svg(chemin: Path, couleur: str | None = None) -> str:
    svg = chemin.read_text(encoding="utf-8")
    if couleur:
        svg = svg.replace("currentColor", couleur)
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


MOTIFS = json.loads((ICI / "icones-aliments.json").read_text(encoding="utf-8"))["motifs"]


def nom_icone_aliment(nom: str) -> str:
    n = normaliser(nom)
    for motif, icone in MOTIFS:
        if re.search(motif, n) and (ICONES_ALIMENTS / f"{icone}.svg").exists():
            return icone
    return "seedling"


def img(soup, src: str, classe: str) -> Tag:
    return soup.new_tag("img", attrs={"src": src, "alt": "", "class": classe})


def img_aliment(soup, nom_icone: str, classe: str = "ic-aliment") -> Tag:
    return img(soup, uri_svg(ICONES_ALIMENTS / f"{nom_icone}.svg"), classe)


def img_ui(soup, nom: str, couleur: str = "#ffffff", classe: str = "ic") -> Tag:
    return img(soup, uri_svg(ICONES_UI / f"{nom}.svg", couleur), classe)


def texte(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ")).strip()


def polices_css() -> str:
    regles = []
    for fichier, famille, graisse, style in [
        ("inter-latin-400-normal.woff2", "Inter", 400, "normal"),
        ("inter-latin-500-normal.woff2", "Inter", 500, "normal"),
        ("inter-latin-600-normal.woff2", "Inter", 600, "normal"),
        ("inter-latin-700-normal.woff2", "Inter", 700, "normal"),
        ("inter-latin-800-normal.woff2", "Inter", 800, "normal"),
        ("inter-latin-400-italic.woff2", "Inter", 400, "italic"),
        ("inter-latin-600-italic.woff2", "Inter", 600, "italic"),
        ("dm-serif-display-latin-400-normal.woff2", "DM Serif Display", 400, "normal"),
    ]:
        chemin = POLICES / fichier
        if not chemin.exists():
            continue
        donnees = base64.b64encode(chemin.read_bytes()).decode("ascii")
        regles.append(
            f'@font-face {{ font-family: "{famille}"; font-weight: {graisse}; font-style: {style}; '
            f'src: url(data:font/woff2;base64,{donnees}) format("woff2"); }}'
        )
    return "\n".join(regles)


def est_nouveau(el) -> bool:
    return isinstance(el, Tag) and el.name == "strong" and texte(el).upper().startswith("NOUVEAU")


# ---------- Transformations ----------

def couverture(soup, type_guide, h1, sous_titre, dates, avertissement, date_maj):
    sec = soup.new_tag("section", attrs={"class": "couverture"})
    bloc = soup.new_tag("div", attrs={"class": "couv-texte"})
    etiquette = soup.new_tag("div", attrs={"class": "couv-etiquette"})
    etiquette.append(img_ui(soup, "sprout"))
    etiquette.append("Guide d'achat bio · Québec")
    bloc.append(etiquette)
    bloc.append(h1)
    if sous_titre is not None:
        sous_titre["class"] = "couv-sous-titre"
        bloc.append(sous_titre)
    if date_maj:
        maj = soup.new_tag("div", attrs={"class": "couv-maj"})
        maj.string = f"Mise à jour : {date_maj}"
        bloc.append(maj)
    if dates is not None:
        dates["class"] = "couv-dates"
        bloc.append(dates)
    sec.append(bloc)

    centre_nom, orbite = COUVERTURE[type_guide]
    illu = soup.new_tag("div", attrs={"class": "couv-illustration"})
    centre = soup.new_tag("div", attrs={"class": "centre"})
    nom_centre = centre_nom if (ICONES_ALIMENTS / f"{centre_nom}.svg").exists() else "seedling"
    centre.append(img_aliment(soup, nom_centre, "illu"))
    illu.append(centre)
    for i, nom in enumerate(orbite):
        angle = -math.pi / 2 + 2 * math.pi * i / len(orbite)
        x = 50 + 39 * math.cos(angle)
        y = 50 + 39 * math.sin(angle)
        bulle = soup.new_tag("div", attrs={"class": "orbite", "style": f"left:{x:.2f}%;top:{y:.2f}%"})
        bulle.append(img_aliment(soup, nom, "illu"))
        illu.append(bulle)
    sec.append(illu)

    if avertissement is not None:
        av = soup.new_tag("div", attrs={"class": "couv-avertissement"})
        av.append(avertissement)
        sec.append(av)
    pied = soup.new_tag("div", attrs={"class": "couv-pied"})
    pied.string = "publications.reny.ca"
    sec.append(pied)
    return sec


def bandeau(soup, titre_el, couleur, icone, desc=None, titre_texte=None):
    entete = soup.new_tag("header", attrs={"class": f"bandeau {couleur}"})
    rond = soup.new_tag("span", attrs={"class": "bandeau-icone"})
    rond.append(img_ui(soup, icone))
    entete.append(rond)
    corps = soup.new_tag("div")
    if titre_el is not None:
        corps.append(titre_el)
    else:
        t = soup.new_tag("div", attrs={"class": "bandeau-titre"})
        t.string = titre_texte
        corps.append(t)
    if desc is not None:
        desc["class"] = "bandeau-desc"
        corps.append(desc)
    entete.append(corps)
    return entete


def journal(soup, bq):
    paras = [p for p in bq.find_all("p", recursive=False)]
    bloc = soup.new_tag("div", attrs={"class": "journal"})
    titre = soup.new_tag("div", attrs={"class": "carte-titre"})
    titre.append(img_ui(soup, "history", "#14532d"))
    entrees = paras
    premier_strong = paras[0].find("strong") if paras else None
    if premier_strong is not None and "journal" in normaliser(texte(premier_strong)):
        titre.append(texte(premier_strong))
        bloc.append(titre)
        intro = paras[0]
        premier_strong.extract()
        if intro.contents and isinstance(intro.contents[0], NavigableString):
            debut = re.sub(r"^\s*—\s*", "", str(intro.contents[0]))
            intro.contents[0].replace_with(debut[:1].upper() + debut[1:])
        for s in intro.find_all("strong"):
            if est_nouveau(s):
                s["class"] = "nouveau"
        intro["class"] = "journal-intro"
        bloc.append(intro)
        entrees = paras[1:]
    else:
        titre.append("Journal des mises à jour")
        bloc.append(titre)
    frise = soup.new_tag("ol", attrs={"class": "frise"})
    premiere_date = None
    for p in entrees:
        contenu = p.decode_contents()
        m = re.match(r"\s*([^—<]{3,40}?)\s+—\s+(.*)$", contenu, re.S)
        li = soup.new_tag("li")
        if m:
            date, reste = m.group(1).strip(), m.group(2)
            premiere_date = premiere_date or date
            d = soup.new_tag("span", attrs={"class": "frise-date"})
            d.string = date
            li.append(d)
            corps = BeautifulSoup(f'<span class="frise-texte">{reste}</span>', "html.parser")
            li.append(corps)
        else:
            li.append(BeautifulSoup(contenu, "html.parser"))
        frise.append(li)
    bloc.append(frise)
    return bloc, premiere_date


def lire_tableau(table):
    entetes = [normaliser(texte(th)) for th in table.find("thead").find_all("th")]
    lignes = []
    for tr in table.find("tbody").find_all("tr", recursive=False):
        cellules = tr.find_all("td", recursive=False)
        lignes.append(dict(zip(entetes, cellules)))
    return entetes, lignes


def nom_aliment(cellule) -> str:
    morceaux = []
    for enfant in cellule.children:
        if est_nouveau(enfant):
            continue
        morceaux.append(enfant.get_text(" ") if isinstance(enfant, Tag) else str(enfant))
    return re.sub(r"\s+", " ", "".join(morceaux)).strip()


def habiller_tableau(soup, table, couleur):
    entetes, lignes = lire_tableau(table)
    table["class"] = f"guide {couleur}"
    for cg in table.find_all("colgroup"):
        cg.decompose()
    colgroup = soup.new_tag("colgroup")
    noms_col = {"#": "col-rang", "rang": "col-rang", "aliment": "col-aliment", "choix": "col-choix",
                "pourquoi": "col-pourquoi", "sources": "col-sources"}
    for e in entetes:
        colgroup.append(soup.new_tag("col", attrs={"class": noms_col.get(e, "")}))
    table.insert(0, colgroup)
    for th in table.find("thead").find_all("th"):
        th.attrs.pop("style", None)

    for ligne in lignes:
        for cle, td in ligne.items():
            td.attrs.pop("style", None)
            if cle in ("#", "rang"):
                td["class"] = "rang"
                t = texte(td)
                m = re.match(r"^(\d+)\s*(?:([↑↓])\s*(.+))?$", t)
                if m:
                    td.clear()
                    num = soup.new_tag("span", attrs={"class": "rang-num"})
                    num.string = m.group(1)
                    td.append(num)
                    if m.group(2):
                        mv = soup.new_tag("span", attrs={"class": "mvt " + ("haut" if m.group(2) == "↑" else "bas")})
                        mv.string = f"{m.group(2)} {m.group(3)}"
                        td.append(mv)
            elif cle == "aliment":
                td["class"] = "aliment"
                nom = nom_aliment(td)
                badges = [enf for enf in list(td.children) if est_nouveau(enf)]
                reste = [enf for enf in list(td.children) if enf not in badges]
                td.clear()
                ligne_div = soup.new_tag("div", attrs={"class": "aliment-ligne"})
                ligne_div.append(img_aliment(soup, nom_icone_aliment(nom)))
                corps = soup.new_tag("div")
                for b in badges:
                    pastille = soup.new_tag("span", attrs={"class": "nouveau"})
                    pastille.string = texte(b)
                    corps.append(pastille)
                    corps.append(soup.new_tag("br"))
                nom_span = soup.new_tag("span")
                for enf in reste:
                    nom_span.append(enf)
                # Retire l'espace laissée devant le nom par la puce NOUVEAU.
                if nom_span.contents and isinstance(nom_span.contents[0], NavigableString):
                    nom_span.contents[0].replace_with(nom_span.contents[0].lstrip())
                corps.append(nom_span)
                ligne_div.append(corps)
                td.append(ligne_div)
            elif cle == "choix":
                t = texte(td)
                n = normaliser(t)
                classe = "choix-bio" if n == "bio" else ("choix-possible" if n.startswith("bio") else "choix-conv")
                td.clear()
                pastille = soup.new_tag("span", attrs={"class": f"choix {classe}"})
                pastille.string = t
                td.append(pastille)
                td["class"] = "choix-cell"
            elif cle == "pourquoi":
                td["class"] = "pourquoi"
            elif cle == "sources":
                td["class"] = "sources"
    return lignes


def apercu(soup, categories, type_guide):
    sec = soup.new_tag("section", attrs={"class": "apercu"})
    sous = "Tous les aliments du guide, du plus au moins prioritaire pour le bio"
    sec.append(bandeau(soup, None, "c-neutre", "list-checks", titre_texte="Vue d'ensemble",
                       desc=BeautifulSoup(f"<p>{sous}</p>", "html.parser").p))
    grille = soup.new_tag("div", attrs={"class": f"apercu-grille cols-{len(categories)}"})
    for cat in categories:
        col = soup.new_tag("div", attrs={"class": f"apercu-col {cat['couleur']}"})
        tete = soup.new_tag("div", attrs={"class": "apercu-tete"})
        tete.append(img_ui(soup, cat["icone"]))
        etiquette = soup.new_tag("div")
        titre = cat["titre"].replace("■", "").strip()
        if "—" in titre:
            principal, detail = [x.strip() for x in titre.split("—", 1)]
            principal = principal[:1] + principal[1:].lower()
            etiquette.append(principal)
            petit = soup.new_tag("small")
            petit.string = detail
            etiquette.append(petit)
        else:
            etiquette.append(titre)
        tete.append(etiquette)
        col.append(tete)
        ul = soup.new_tag("ul")
        for ligne in cat["lignes"]:
            li = soup.new_tag("li")
            n = soup.new_tag("span", attrs={"class": "n"})
            n.string = ligne["num"]
            li.append(n)
            li.append(img_aliment(soup, nom_icone_aliment(ligne["nom"]), "ic-mini"))
            nom = soup.new_tag("span", attrs={"class": "nom"})
            nom.string = re.sub(r"\s*\([^)]*\)", "", ligne["nom"]).strip()
            li.append(nom)
            if ligne["nouveau"]:
                pt = soup.new_tag("span", attrs={"class": "point-nouveau"})
                pt.string = "NOUVEAU"
                li.append(pt)
            ul.append(li)
        col.append(ul)
        grille.append(col)
    sec.append(grille)
    return sec


def legende(soup, categories, type_guide):
    carte = soup.new_tag("div", attrs={"class": "carte carte-legende"})
    titre = soup.new_tag("div", attrs={"class": "carte-titre"})
    titre.append(img_ui(soup, "info", "#14532d"))
    titre.append("Repères visuels")
    carte.append(titre)
    ul = soup.new_tag("ul", attrs={"class": "legende"})
    for cat in categories:
        li = soup.new_tag("li", attrs={"class": cat["couleur"]})
        li.append(soup.new_tag("span", attrs={"class": "pastille-couleur"}))
        li.append(cat["titre"].replace("■", "").strip())
        ul.append(li)
    li = soup.new_tag("li")
    s = soup.new_tag("span", attrs={"class": "nouveau"})
    s.string = "Nouveau · date"
    li.append(s)
    li.append("ajout ou changement récent (14 jours)")
    ul.append(li)
    li = soup.new_tag("li")
    for cls, txt in (("haut", "↑ +n"), ("bas", "↓ -n")):
        s = soup.new_tag("span", attrs={"class": f"mvt {cls}", "style": "display:inline-block;margin:0"})
        s.string = txt
        li.append(s)
    li.append("déplacement depuis la version précédente")
    ul.append(li)
    if type_guide == "fl":
        li = soup.new_tag("li")
        for cls, txt in (("choix-bio", "BIO"), ("choix-possible", "BIO si possible"), ("choix-conv", "Conventionnel")):
            s = soup.new_tag("span", attrs={"class": f"choix {cls}"})
            s.string = txt
            li.append(s)
        ul.append(li)
    carte.append(ul)
    return carte


def icone_chapitre(titre_norm: str) -> str:
    for cle, icone in (("conseil", "lightbulb"), ("methodologie", "microscope"), ("sources", "book-open"),
                       ("provenance", "map-pin"), ("strategie", "wallet")):
        if cle in titre_norm:
            return icone
    return "leaf"


def cartes_depuis_liste(soup, ul, nb, couleurs=None, icones_ui=None):
    grille = soup.new_tag("div", attrs={"class": "cartes", "style": f"--nb:{nb}"})
    for i, li in enumerate(ul.find_all("li", recursive=False)):
        couleur = couleurs[i] if couleurs and i < len(couleurs) else "c-neutre"
        carte = soup.new_tag("div", attrs={"class": f"carte-conseil {couleur}"})
        rond = soup.new_tag("span", attrs={"class": "rond"})
        etiquette = next((s for s in li.find_all("strong") if not est_nouveau(s)), None)
        etiquette_txt = texte(etiquette) if etiquette else texte(li)
        if icones_ui:
            nom_ui = next((ic for cle, ic in icones_ui if cle in normaliser(etiquette_txt)), "leaf")
            rond.append(img_ui(soup, nom_ui, "#14532d"))
        else:
            rond.append(img_aliment(soup, nom_icone_aliment(etiquette_txt)))
        carte.append(rond)
        corps = soup.new_tag("div")
        for enf in list(li.children):
            corps.append(enf)
        carte.append(corps)
        grille.append(carte)
    ul.replace_with(grille)


# ---------- Programme principal ----------

def construire(md_path: Path, pdf_path: Path) -> int:
    md = md_path.read_text(encoding="utf-8")
    html_frag = subprocess.run(
        ["pandoc", str(md_path), "--from", "markdown+pipe_tables-smart", "--to", "html5", "--columns=100000"],
        capture_output=True, text=True, check=True,
        env={"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "PATH": "/usr/local/bin:/usr/bin:/bin"},
    ).stdout
    source = BeautifulSoup(html_frag, "html.parser")
    elements = [e for e in source.contents if isinstance(e, Tag)]

    h2s = [e for e in elements if e.name == "h2"]
    type_guide = "fl" if any("PRIORIT" in texte(h).upper() for h in h2s) else "aliments"

    # Éléments attendus pour la vérification finale.
    attendus = []
    h1 = next(e for e in elements if e.name == "h1")
    attendus.append(texte(h1))
    for h in h2s:
        attendus.append(texte(h).replace("■", "").strip())
    for table in source.find_all("table"):
        _, lignes = lire_tableau(table)
        for ligne in lignes:
            cell = ligne.get("aliment")
            if cell is not None:
                attendus.append(nom_aliment(cell))
    derniere = next((l for l in reversed(md.splitlines()) if l.strip()), "")

    i_h1 = elements.index(h1)
    avant = elements[:i_h1]
    avertissement = next((e for e in avant if e.name == "p"), None)
    i_bq = next((i for i, e in enumerate(elements) if e.name == "blockquote"), None)
    i_h2 = elements.index(h2s[0]) if h2s else len(elements)
    entre = elements[i_h1 + 1:(i_bq if i_bq is not None else i_h2)]
    paras_entete = [e for e in entre if e.name == "p"]
    sous_titre = paras_entete[0] if paras_entete else None
    dates = paras_entete[1] if len(paras_entete) > 1 else None
    intro = [e for e in elements[(i_bq + 1 if i_bq is not None else i_h1 + 1):i_h2]
             if e not in paras_entete]

    doc = BeautifulSoup("<!doctype html><html lang=\"fr-CA\"><head><meta charset=\"utf-8\"></head><body></body></html>",
                        "html.parser")
    titre_page = doc.new_tag("title")
    titre_page.string = texte(h1)
    doc.head.append(titre_page)
    style = doc.new_tag("style")
    pied = ("Guide bio · Aliments hors fruits et légumes" if type_guide == "aliments"
            else "Guide bio · Fruits et légumes")
    style.string = (polices_css() + "\n" + (ICI / "theme.css").read_text(encoding="utf-8")
                    + f'\n@page {{ @bottom-left {{ content: "{pied} · publications.reny.ca"; }} }}\n')
    doc.head.append(style)
    doc.body["class"] = f"guide-{type_guide}"

    # Journal (avant la couverture, pour connaître la date de mise à jour).
    bloc_journal, date_maj = (journal(doc, elements[i_bq]) if i_bq is not None else (None, None))

    doc.body.append(couverture(doc, type_guide, h1, sous_titre, dates, avertissement, date_maj))

    # Chapitres : chaque titre « ## » et ce qui le suit.
    couleurs = COULEURS_FL if type_guide == "fl" else COULEURS_ALIMENTS
    icones_cat = ICONES_CAT_FL if type_guide == "fl" else ICONES_CAT_ALIMENTS
    chapitres = []
    courant = None
    for e in elements[i_h2:]:
        if e.name == "h2":
            courant = {"h2": e, "contenu": []}
            chapitres.append(courant)
        elif courant is not None:
            courant["contenu"].append(e)

    categories = []
    for ch in chapitres:
        if ch["contenu"] and any(x.name == "table" for x in ch["contenu"]) and len(categories) < len(couleurs):
            k = len(categories)
            ch["couleur"], ch["icone"] = couleurs[k], icones_cat[k]
            table = next(x for x in ch["contenu"] if x.name == "table")
            _, lignes = lire_tableau(table)
            resume = []
            for ligne in lignes:
                num_cell = ligne.get("#") if ligne.get("#") is not None else ligne.get("rang")
                m_num = re.match(r"\d+", texte(num_cell)) if num_cell is not None else None
                num = m_num.group(0) if m_num else ""
                cell = ligne["aliment"]
                resume.append({"num": num, "nom": nom_aliment(cell),
                               "nouveau": any(est_nouveau(c) for c in cell.children)})
            categories.append({"titre": texte(ch["h2"]), "couleur": ch["couleur"], "icone": ch["icone"],
                               "lignes": resume})
            ch["categorie"] = True
        else:
            ch["couleur"], ch["icone"] = "c-neutre", icone_chapitre(normaliser(texte(ch["h2"])))
            ch["categorie"] = False

    # Page « Avant de commencer ».
    page_intro = doc.new_tag("section", attrs={"class": "page-intro"})
    page_intro.append(bandeau(doc, None, "c-neutre", "info", titre_texte="Avant de commencer"))
    grille = doc.new_tag("div", attrs={"class": "intro-grille"})
    lire = doc.new_tag("div", attrs={"class": "carte carte-lire"})
    t = doc.new_tag("div", attrs={"class": "carte-titre"})
    t.append(img_ui(doc, "lightbulb", "#14532d"))
    t.append("Comment lire ce guide")
    lire.append(t)
    for e in intro:
        for s in e.find_all("strong"):
            if est_nouveau(s):
                s["class"] = "nouveau"
        lire.append(e)
    grille.append(lire)
    droite = doc.new_tag("div", attrs={"class": "intro-droite"})
    droite.append(legende(doc, categories, type_guide))
    grille.append(droite)
    page_intro.append(grille)
    chapitre_journal = None
    if bloc_journal is not None:
        frise = bloc_journal.find("ol", class_="frise")
        recents = doc.new_tag("div", attrs={"class": "carte carte-recent"})
        t = doc.new_tag("div", attrs={"class": "carte-titre"})
        t.append(img_ui(doc, "history", "#14532d"))
        t.append("Dernière mise à jour")
        recents.append(t)
        ol = doc.new_tag("ol", attrs={"class": "frise frise-recente"})
        for li in frise.find_all("li", recursive=False)[:1]:
            ol.append(copy.copy(li))
        recents.append(ol)
        renvoi = doc.new_tag("p", attrs={"class": "renvoi"})
        renvoi.string = "Historique complet : section « Journal des mises à jour », avant les sources."
        recents.append(renvoi)
        droite.append(recents)
        # Journal complet : son propre chapitre, placé avant les sources.
        chapitre_journal = doc.new_tag("section", attrs={"class": "chapitre c-neutre journal-complet"})
        titre_carte = bloc_journal.find("div", class_="carte-titre")
        titre_j = texte(titre_carte) if titre_carte else "Journal des mises à jour"
        if titre_carte:
            titre_carte.decompose()
        chapitre_journal.append(bandeau(doc, None, "c-neutre", "history", titre_texte=titre_j))
        chapitre_journal.append(bloc_journal)
    doc.body.append(page_intro)

    if categories:
        doc.body.append(apercu(doc, categories, type_guide))

    for ch in chapitres:
        court = any(k in normaliser(texte(ch["h2"])) for k in ("strategie", "conseil"))
        sec = doc.new_tag("section", attrs={"class": f"chapitre {ch['couleur']}" + (" suite" if court else "")})
        h2 = ch["h2"]
        for s in list(h2.strings):
            if "■" in s:
                s.replace_with(s.replace("■", "").lstrip())
        contenu = list(ch["contenu"])
        desc = None
        if contenu and contenu[0].name == "p" and contenu[0].find("em") and texte(contenu[0]) == texte(contenu[0].find("em")):
            desc = contenu.pop(0)
        sec.append(bandeau(doc, h2, ch["couleur"], ch["icone"], desc=desc))
        titre_norm = normaliser(texte(h2))

        if ch["categorie"]:
            for e in contenu:
                if e.name == "table":
                    habiller_tableau(doc, e, ch["couleur"])
                elif e.name == "p" and e.find("em"):
                    e["class"] = "note"
                sec.append(e)
        elif "methodologie" in titre_norm or titre_norm == "sources":
            cols = doc.new_tag("div", attrs={"class": "deux-colonnes" + (" sources-liste" if titre_norm == "sources" else "")})
            for e in contenu:
                cols.append(e)
            sec.append(cols)
        else:
            for e in contenu:
                sec.append(e)
            for ul in sec.find_all("ul", recursive=False):
                items = ul.find_all("li", recursive=False)
                if "strategie" in titre_norm:
                    cartes_depuis_liste(doc, ul, len(items), couleurs=["c-rouge", "c-orange", "c-vert"],
                                        icones_ui=[("priorite absolue", "octagon-alert"), ("deuxieme", "triangle-alert"),
                                                   ("economies", "wallet")])
                elif "provenance" in titre_norm:
                    cartes_depuis_liste(doc, ul, 2, icones_ui=[("importes", "globe"), ("local", "map-pin"),
                                                               ("quebec et du canada", "map-pin"), ("bio", "sprout")])
                elif "conseil" in titre_norm:
                    cartes_depuis_liste(doc, ul, 2 if len(items) != 3 else 3)
            for s in sec.find_all("strong"):
                if est_nouveau(s):
                    s["class"] = "nouveau"
            for p in sec.find_all("p", recursive=False):
                if "conseil" in titre_norm:
                    carte = doc.new_tag("div", attrs={"class": "carte-conseil c-neutre"})
                    rond = doc.new_tag("span", attrs={"class": "rond"})
                    rond.append(img_ui(doc, "droplets", "#14532d"))
                    carte.append(rond)
                    p.wrap(doc.new_tag("div"))
                    corps = p.parent
                    corps.replace_with(carte)
                    carte.append(corps)
        if titre_norm == "sources" and chapitre_journal is not None:
            doc.body.append(chapitre_journal)
            chapitre_journal = None
        doc.body.append(sec)

    if chapitre_journal is not None:
        doc.body.append(chapitre_journal)

    # Vérification : tout le texte attendu est présent.
    page_txt = normaliser(doc.body.get_text(" "))
    manquants = [a for a in attendus if a and normaliser(a) not in page_txt]
    derniere_norm = " ".join(normaliser(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", derniere)).split()[:6])
    derniere_norm = re.sub(r"[*_>#|`]", " ", derniere_norm)
    if derniere_norm and " ".join(derniere_norm.split()) not in " ".join(re.sub(r"[*_>#|`]", " ", page_txt).split()):
        manquants.append("dernière ligne : " + derniere[:60])
    if manquants:
        print("ÉCHEC : éléments absents de la page : " + "; ".join(manquants[:10]), file=sys.stderr)
        return 1

    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        print("Chrome ou Chromium introuvable", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "guide.html"
        page.write_text(str(doc), encoding="utf-8")
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={tmp}/profil", f"--print-to-pdf={pdf_path}", page.as_uri()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
        if "--garder-html" in sys.argv:
            shutil.copy(page, pdf_path.with_suffix(".html"))
    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        print("Le PDF n'a pas été produit", file=sys.stderr)
        return 1
    print(f"OK {pdf_path} ({type_guide}, {len(categories)} catégories, "
          f"{sum(len(c['lignes']) for c in categories)} aliments)")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(construire(Path(args[0]).resolve(), Path(args[1]).resolve()))
