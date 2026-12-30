# Onoma

Anthroponym - Explore les prenoms personnels, leurs cultures et leurs histoires.

Dashboard Streamlit hors ligne pour explorer des prenoms attribues aux nouveau-nes a partir de fichiers open data importes manuellement par l'utilisateur.

Ce projet n'est pas centre sur la France: l'INSEE est une source documentee parmi d'autres. L'architecture est multi-pays, multi-formats, multi-langues, multi-periodes et multi-niveaux geographiques.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
streamlit run app.py
```

Scripts equivalents:

```bash
scripts/install.sh
scripts/run.sh
```

## Paquet portable macOS

Le ZIP portable contient le code, la configuration, les donnees Parquet normalisees, les metadonnees de sources et les paquets Python dans `wheelhouse/`.

Apres decompression sur un autre Mac:

```bash
./INSTALL.command
./RUN.command
```

`INSTALL.command` cree `.venv`, installe les dependances depuis `wheelhouse/` si present, puis lance les tests.
`RUN.command` lance l'app sur `http://127.0.0.1:8522` par defaut.

Pour choisir un autre port:

```bash
PORT=8533 ./RUN.command
```

## Mode demo

```bash
python scripts/make_demo_data.py
```

Ce mode genere quatre datasets synthetiques FR/BE/CH/IT. Ils sont etiquetes `DONNEES DE TEST - NON REELLES` et ne doivent jamais etre confondus avec des statistiques officielles.

## Import reel INSEE

Avec autorisation explicite de telechargement, le fichier national INSEE peut etre importe ainsi:

```bash
curl -L -o data/raw/FR/fr_insee_national_1900_2025/prenoms-2025-nat_csv.zip \
  https://www.insee.fr/fr/statistiques/fichier/8595130/prenoms-2025-nat_csv.zip
python scripts/import_insee_real.py
```

Source documentee: https://www.insee.fr/fr/statistiques/8595130?sommaire=8595113

## Structure

- `app.py`: vue d'ensemble.
- `pages/`: pages Streamlit.
- `src/`: couches applicatives separees: import, mapping, normalisation, validation, stockage, requetes, metriques, blocs, vues, exports.
- `config/`: catalogues YAML pour sources, pays, blocs, mappings, sexe, dictionnaire etymologique.
- `data/raw/`: fichiers originaux conserves intacts.
- `data/normalized/`: Parquet normalises, un fichier par dataset.
- `data/metadata/`: registre et rapports qualite.
- `data/saved_views/`: vues sauvegardees JSON.
- `data/geography/`: GeoJSON utilisateur.
- `tests/`: fixtures et tests synthetiques.

## Formats acceptes

Import: CSV, TSV, JSON tableau d'objets, NDJSON, XLSX, Parquet.

Stockage interne: Parquet. Requetes: DuckDB sur Parquet, sans charger toute la base en memoire.

## Schema normalise

Chaque table normalisee contient les colonnes:

`country_code`, `country_name`, `year`, `first_name`, `first_name_original`, `first_name_normalized`, `sex`, `count`, `rank`, `percentage`, `frequency_per_10000`, `geographic_level`, `geographic_code`, `geographic_name`, `region_code`, `region_name`, `source_id`, `source_name`, `source_url`, `data_period_start`, `data_period_end`, `privacy_threshold`, `suppressed`, `suppression_reason`, `rounding_rule`, `comparability_status`, `notes`.

Le prenom original n'est jamais ecrase. `first_name_normalized` sert uniquement a la recherche.

## Import d'un pays

1. Placer le fichier original dans `data/raw/{country_code}/{dataset_id}/` ou utiliser la page **Datasets importes**.
2. Confirmer les metadonnees: pays, organisme, source, periode, niveau geographique, seuil de confidentialite, arrondi, notes.
3. Confirmer ou corriger le mapping de colonnes.
4. Valider le dataset.
5. Integrer: le mapping est sauvegarde dans `config/dataset_mappings.yml`, le Parquet dans `data/normalized/`, le registre dans `data/metadata/dataset_registry.json`.

## Ajouter un bloc

Modifier `config/country_blocks.yml`:

- `block_id`
- `name`
- `description`
- `countries`
- `definition_date`
- `type`
- `source`

Les blocs sont analytiques, pas des sources statistiques officielles. Les pays sans donnees sont exclus et listes, jamais remplaces par zero.

## Ajouter une entree etymologique

Modifier `config/name_dictionaries.yml` avec:

`first_name`, `language_origin`, `cultural_origin`, `meaning`, `etymology`, `variants`, `related_names`, `dictionary_url`, `etymology_source`, `confidence`, `notes`.

L'etymologie est strictement separee des statistiques.

## Sources documentees

`config/sources.yml` documente notamment: France INSEE, Belgique Statbel, Suisse OFS, Italie ISTAT, Espagne INE, Danemark, Angleterre et pays de Galles ONS, Autriche, Paris, data.europa.eu, Allemagne non comparable.

Une source documentee n'est pas integree tant qu'un fichier utilisateur n'a pas ete importe.

## Limites statistiques

- Ces donnees decrivent generalement les prenoms attribues aux nouveau-nes, pas les personnes vivantes portant ce prenom.
- Les periodes, seuils, arrondis, methodes et niveaux geographiques varient selon pays et sources.
- Une donnee absente, masquee ou non comparable n'est jamais transformee en zero.
- Les variantes orthographiques ne sont pas fusionnees par defaut.
- `data.europa.eu` est un catalogue de decouverte, pas une base harmonisee.

## Tests et validation

```bash
pytest
python scripts/validate_datasets.py
```

La suite couvre import multi-format, mapping, normalisation, masquage `<5`, metriques, couverture, blocs, requetes booleennes, securite SQL, vues et exports.

## Exports

Formats supportes: CSV, XLSX, JSON, Parquet, PNG, SVG, HTML.

L'export XLSX contient les feuilles:

- `donnees_filtrees`
- `statistiques`
- `pics_popularite`
- `sources`
- `methodologie`
- `qualite`

## Licence

Code sous licence MIT. Les donnees importees restent sous la licence de leurs producteurs. Le projet ne telecharge aucune donnee automatiquement.

## Guide des interfaces

La légende identifie les séries. Lire les variations sur l’axe du temps puis consulter les lignes du tableau.

![Comparer des courbes](docs/screenshots/accueil/comparer-des-courbes-0eb547.png)

[Consulter le guide · 1 vue](docs/guide-interfaces.md)
