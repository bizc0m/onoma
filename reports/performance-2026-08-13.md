# Performance Onoma 0.6.0

## Constats mesures

- `outputs/onoma.html`: 17 Mo.
- `outputs/onoma-standalone.html`: 17 Mo.
- `dist/onoma-standalone.zip`: 4,9 Mo.
- Donnees embarquees: 724 645 lignes nationales, 49 163 prenoms.

## Pourquoi c'est lent

1. Le HTML autonome embarque tout le dataset en JSON inline: le navigateur doit charger, parser et allouer les 724 645 lignes avant interaction.
2. Chaque rendu recalcule les lignes selectionnees depuis les series par prenom et variantes.
3. `render()` redessine aussi les modules, le tableau, la legende et le graphique.
4. Les sliders de periode et le resize declenchaient des rendus en rafale; 0.6.0 les regroupe avec `requestAnimationFrame`.

## Corrections 0.6.0

- Rangée de prenoms compacte type legende, avec croix de suppression.
- Version visible dans le HTML: `v0.6.0`.
- Rendu throttle sur sliders et resize.

## Pour aller plus vite ensuite

1. Garder le HTML leger et charger les donnees dans un fichier separe compresse.
2. Precalculer un index `prenom -> annee -> sexe -> valeurs` au build.
3. Charger uniquement les prenoms selectionnes au lieu de tout le dataset.
4. Mettre les calculs lourds dans un Web Worker.
5. Mettre en cache `selectedRows` par cle `prenoms + sexe + periode + mesure`.
