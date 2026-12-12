# Thème « présentation » des guides bio

`construire.py` transforme un guide Markdown (série `guide-bio-aliments` ou `guide-bio-fruits-legumes`) en PDF lettre paysage :
page couverture, page « Avant de commencer » (lecture, repères visuels, dernière mise à jour), vue d'ensemble de tous les aliments,
une section colorée par catégorie avec tableaux habillés (icônes d'aliments, rangs, flèches de déplacement, pastilles NOUVEAU et
Choix), conseils en cartes, méthodologie et sources sur deux colonnes, journal complet avant les sources.

Le Markdown reste la seule source : le script ne réécrit aucun texte du guide. Avant d'imprimer, il vérifie que le titre, chaque
titre de section, chaque aliment et la dernière ligne du Markdown se retrouvent dans la page.

```
python3 outils/theme-guides/construire.py <guide.md> <sortie.pdf>
python3 outils/verifier_pdf.py <guide.md> <sortie.pdf>
```

Dépendances : pandoc, Chrome ou Chromium, Python 3 avec BeautifulSoup (bs4). Les polices et les icônes sont dans ce dossier, sans
accès réseau.

- `theme.css` : couleurs, mise en page, typographie.
- `icones-aliments.json` : icône de chaque aliment (expressions régulières sur le nom). Un aliment sans correspondance reçoit une pousse.
- `icones/aliments/` et `icones/ui/` : icônes SVG.
- `polices/` : Inter et DM Serif Display (woff2).

## Licences

- Icônes d'aliments : Fluent Emoji (Microsoft), licence MIT, via @iconify-json/fluent-emoji-flat.
- Icônes d'interface : Lucide, licence ISC, via @iconify-json/lucide.
- Polices : Inter (Rasmus Andersson) et DM Serif Display (Colophon Foundry), SIL Open Font License 1.1 (voir `polices/`).
