# 📡 Pipeline de Scraping — Tunisie Telecom

> **Projet de soutenance** : Construction d'un dataset Q/R pour entraîner un chatbot de service client à partir des données officielles de Tunisie Telecom.

---

## 🎯 Objectif

Automatiser la collecte, le nettoyage et la structuration des informations sur les **offres et services** de Tunisie Telecom (mobile, internet fixe, roaming, B2B, services à valeur ajoutée) afin de constituer un dataset exploitable pour entraîner un chatbot IA.

---

## 🏗️ Architecture de la Pipeline

```
┌─────────────────────────────────────────────────────────────────┐
│                    PIPELINE ETL (10 ÉTAPES)                     │
└─────────────────────────────────────────────────────────────────┘

   [1] CONFIG          ─►  Configuration centralisée (URLs, délais)
        │
   [2] LOGGING         ─►  Traçabilité console + fichier
        │
   [3] ROBOTS.TXT      ─►  Vérification éthique (RobotsChecker)
        │
   [4] HTTP FETCH      ─►  Téléchargement avec cache + retry (HTTPFetcher)
        │
   [5] HTML PARSE      ─►  Extraction sémantique BeautifulSoup (HTMLParser)
        │
   [6] CLEAN           ─►  Normalisation texte (regex, espaces, encodage)
        │
   [7] STRUCTURE       ─►  Mapping vers dataclasses (ScrapedPage)
        │
   [8] Q/R GENERATE    ─►  Templates de questions (QAGenerator)
        │
   [9] EXPORT          ─►  JSON + JSONL + Stats (DatasetExporter)
        │
   [10] ORCHESTRATE    ─►  Pipeline complète (TTScraperPipeline)
```

---

## 📁 Structure du projet

```
scraping_pipeline/
├── scraper_tt.py           # Pipeline principale (~600 lignes)
├── requirements.txt        # Dépendances Python
├── README.md               # Ce fichier
├── cache_html/             # Cache des pages HTML téléchargées
├── output/
│   ├── dataset.json        # Dataset complet structuré
│   ├── dataset.jsonl       # Format ML (1 exemple/ligne)
│   └── stats.json          # Statistiques pour soutenance
└── scraping.log            # Journal d'exécution
```

---

## 🚀 Installation & Utilisation

### Installation

```bash
# 1. Créer un environnement virtuel
python3 -m venv venv
source venv/bin/activate    # Linux/Mac
# ou : venv\Scripts\activate    # Windows

# 2. Installer les dépendances
pip install -r requirements.txt
```

### Exécution

```bash
# Pipeline complète (par défaut)
python scraper_tt.py

# Avec options
python scraper_tt.py --mode full --output dataset.json
python scraper_tt.py --no-cache    # Force re-téléchargement
```

---

## 🧱 Composants techniques

### 1. **`Config`** — Configuration centralisée
Toutes les constantes (URLs, délais, timeouts) sont regroupées dans une classe pour faciliter la maintenance.

### 2. **`RobotsChecker`** — Conformité éthique
Lit `robots.txt` avant tout scraping et respecte les directives du site.
> **Principe** : Toujours scraper de manière éthique et respectueuse.

### 3. **`HTTPFetcher`** — Client HTTP robuste
- ✅ **Cache disque** : Évite de re-télécharger une URL déjà visitée (gain de temps + politesse réseau)
- ✅ **Retry exponential backoff** : 3 tentatives avec attente croissante
- ✅ **Rate limiting** : 2 secondes entre requêtes (charge minimale du serveur)
- ✅ **Headers réalistes** : User-Agent transparent, Accept-Language fr-FR

### 4. **`HTMLParser`** — Extraction sémantique
- Utilise **BeautifulSoup** pour naviguer le DOM
- **Sélecteurs CSS configurables** par type d'élément
- **Suppression du bruit** (scripts, styles, navigation, footer)
- **Extraction d'entités** : prix (DT/millimes/Go), codes USSD (`*XXX#`)

### 5. **`QAGenerator`** — Génération Q/R
Transforme une page scrapée en plusieurs paires question/réponse via des **templates** :
- 4 templates pour la **description**
- 3 templates pour le **prix**
- 3 templates pour la **souscription**
- 3 templates pour les **codes USSD**
- 3 templates pour l'**éligibilité**

### 6. **`DatasetExporter`** — Sortie multi-format
- **JSON** : Format structuré pour analyse
- **JSONL** : Format conversation `{messages: [user, assistant]}` standard pour fine-tuning LLM
- **Stats** : Métriques (nombre par catégorie, longueur moyenne) pour la soutenance

---

## 📊 Catégories couvertes

| Catégorie | Offres incluses |
|-----------|-----------------|
| **Mobile prépayé** | Trankil, Hayya, Mriguel, Pass Étudiant, HadraNet |
| **Mobile postpayé** | OH!Méga, OH!La Voix, Forfaits Data Only |
| **Internet fixe** | WAFFI (ADSL/VDSL), Fibre RAPIDO, Box 5G, Netbox |
| **Roaming** | Pass Roaming Data, SMART Roaming, Pass Partout, Ehdia Roaming |
| **B2B Entreprises** | Corporate Winner, Easy Pro, Privilège, PACK PRO, SMS+ |
| **Services VAS** | Mouzikti, MY TT, TelecoMoney, TTCash |
| **Portabilité** | Migration in/out, code RIO `*172#` |
| **Codes USSD** | `*140#`, `*235#`, `*127#`, `*208#`, etc. |

---

## 🔬 Choix techniques justifiés (pour la soutenance)

### Pourquoi BeautifulSoup et pas Scrapy ?
- ✅ **Simplicité** : pas de framework lourd, code plus lisible
- ✅ **Volume modéré** : ~50-100 pages, pas besoin de distribution
- ✅ **Apprentissage** : meilleur pour comprendre les concepts

### Pourquoi un cache disque ?
- ✅ **Politesse** : évite de surcharger le serveur de TT
- ✅ **Reprise sur erreur** : si la pipeline plante, on ne re-télécharge pas
- ✅ **Reproductibilité** : analyses successives sur les mêmes données

### Pourquoi des dataclasses ?
- ✅ **Typage** : auto-complétion IDE + validation
- ✅ **Sérialisation** : `asdict()` pour export JSON immédiat
- ✅ **Code propre** : pas de dictionnaires anonymes

### Pourquoi JSONL pour le ML ?
- ✅ **Standard** : format attendu par OpenAI, HuggingFace, Anthropic
- ✅ **Streaming** : lecture ligne par ligne sans charger tout en mémoire
- ✅ **Robustesse** : une erreur sur une ligne ne casse pas le fichier

---

## ⚠️ Considérations éthiques

Ce script respecte strictement :
1. **Le fichier `robots.txt`** du site cible
2. **Un délai de 2 secondes** entre chaque requête (politesse)
3. **Un User-Agent transparent** identifiant le projet académique
4. **Aucune donnée personnelle** n'est collectée
5. **Source citée** dans chaque entrée du dataset (`source_url`)

---

## 📈 Métriques attendues

- **Pages scrapées** : ~30-50
- **Paires Q/R générées** : ~200-400 (avec templates × pages)
- **Couverture catégories** : 8 catégories principales
- **Temps d'exécution** : ~3-5 minutes (avec délais)

---

## 🎓 Pour la soutenance

### Points à mettre en avant :

1. **Architecture modulaire** : chaque classe = une responsabilité (SOLID)
2. **Robustesse** : gestion d'erreurs à tous les niveaux
3. **Scalabilité** : ajouter une catégorie = ajouter une URL dans `SEED_URLS`
4. **Reproductibilité** : cache + logs détaillés
5. **Éthique** : robots.txt, rate limiting, transparence
6. **Pipeline ML-ready** : sortie JSONL directement utilisable

### Démonstration en live :

```bash
# 1. Montrer le fichier de logs en temps réel
tail -f scraping.log

# 2. Lancer la pipeline
python scraper_tt.py

# 3. Inspecter le résultat
cat output/stats.json
head -3 output/dataset.jsonl
```

---

## 📚 Sources de données

- **Site officiel** : https://www.tunisietelecom.tn
- **Boutique en ligne** : https://eshop.tunisietelecom.tn
- **Documentation API** (le cas échéant) : https://docs.tunisietelecom.tn

---

## 👤 Auteur

[Votre Nom] — [Votre Établissement] — 2026

## 📄 Licence

Projet académique — Usage non commercial uniquement.
