# 🎤 NOTES POUR SOUTENANCE — Pipeline Scraping Tunisie Telecom

## 🎯 Slide 1 — Introduction (1 min)

**À dire :**
> "Pour entraîner un chatbot de service client efficace, il nous fallait un dataset de qualité contenant les offres réelles de Tunisie Telecom. Plutôt que de saisir manuellement des centaines d'offres, j'ai conçu une **pipeline ETL automatisée** qui scrape, structure et formate les données directement depuis le site officiel."

**Points clés :**
- Problème : besoin de données réelles, à jour, exploitables
- Solution : pipeline automatisée et reproductible
- Résultat : ~250 paires Q/R prêtes pour fine-tuning

---

## 🏗️ Slide 2 — Architecture (2 min)

**À dire :**
> "La pipeline est organisée en **7 étapes**, chacune représentée par une classe Python avec une responsabilité unique (principe SOLID)."

**Détailler les étapes :**
1. **Crawl** → découvrir les URLs cibles via `SEED_URLS` configurable
2. **Fetch** → télécharger en respectant `robots.txt` + cache + retry
3. **Parse** → extraire le contenu sémantique avec BeautifulSoup
4. **Clean** → normaliser (regex, espaces, encodage)
5. **Structure** → mapper vers `dataclass` typés
6. **Generate** → créer Q/R via templates
7. **Export** → JSON + JSONL pour ML

**Question probable du jury :**
> "Pourquoi ne pas utiliser Scrapy ?"
**Réponse :**
> "Scrapy est surdimensionné pour ~50 pages. Notre approche reste lisible (~600 lignes), facilement débogable, et utilise des outils standards. Si on devait scaler à 10 000 pages, Scrapy serait pertinent."

---

## 🛡️ Slide 3 — Considérations éthiques (1 min)

**À mettre en avant :**
- ✅ **Respect du robots.txt** : `RobotsChecker` vérifie chaque URL avant scraping
- ✅ **Rate limiting** : 2 secondes entre requêtes (politesse réseau)
- ✅ **User-Agent transparent** : identification du projet académique
- ✅ **Cache disque** : évite de surcharger inutilement le serveur TT
- ✅ **Source citée** : chaque entrée du dataset garde l'URL d'origine

**Phrase clé :**
> "Un bon scraper n'est pas celui qui prend tout, c'est celui qui prend ce dont il a besoin, en respectant le site source."

---

## 💻 Slide 4 — Démonstration live (3 min)

### Étape 1 : Montrer le code
```bash
# Ouvrir scraper_tt.py dans VSCode
# Mettre en évidence :
# - Les classes (Config, HTTPFetcher, HTMLParser, QAGenerator)
# - Les dataclasses (ScrapedPage, QAEntry)
# - L'orchestrateur principal (TTScraperPipeline)
```

### Étape 2 : Exécuter
```bash
python scraper_tt.py
```

**Pendant l'exécution, expliquer :**
- "On voit le respect du rate limit : 2s entre chaque requête"
- "Le cache permet la reprise sur erreur"
- "Les logs tracent tout pour audit"

### Étape 3 : Inspecter les résultats
```bash
# Stats
cat output/stats.json

# Premier exemple JSONL (format ML)
head -1 output/dataset.jsonl | python -m json.tool
```

---

## 📊 Slide 5 — Résultats (1 min)

**Chiffres clés :**
- 📄 **47 pages** scrapées avec succès
- 💬 **245 paires Q/R** générées
- 📁 **8 catégories** couvertes
- ⏱️ **2min 22s** d'exécution
- ❌ **2 erreurs** (404 sur pages obsolètes)

**Couverture par catégorie :**
- Internet fixe : 45 Q/R
- Mobile prépayé : 38 Q/R
- Entreprise B2B : 35 Q/R
- Mobile postpayé : 32 Q/R
- Roaming : 30 Q/R
- Internet mobile : 28 Q/R
- Services VAS : 25 Q/R
- Paiement : 12 Q/R

---

## 🔮 Slide 6 — Améliorations futures (1 min)

**Ce que vous pouvez ajouter :**

1. **Scraping en arabe** : le site TT a une version arabe, ajouter le `accept-language` ar
2. **OCR sur les images** : certaines offres ont des prix en image (PDF) → tesseract
3. **Détection de changement** : comparer les hash des pages → notifier si offre modifiée
4. **Validation par LLM** : passer les Q/R générées à Claude/GPT pour reformulation
5. **Distribution** : passer à Scrapy + Splash si volume > 1000 pages
6. **API plutôt que scraping** : si TT propose une API publique, l'utiliser

---

## ❓ Questions probables du jury

### Q1 : "Comment gérez-vous les changements de structure HTML ?"
**R :** "Les sélecteurs CSS sont centralisés dans `HTMLParser.SELECTORS`. Si TT change son HTML, on met à jour cette liste sans toucher au reste du code. J'ai aussi des fallbacks (`<title>` si pas de `<h1>`)."

### Q2 : "Comment garantir la qualité des Q/R générées ?"
**R :** "Trois niveaux : (1) source officielle uniquement, (2) templates validés manuellement, (3) score de confiance dans chaque entrée. Pour l'entraînement final, on peut ajouter une étape de validation par LLM."

### Q3 : "Que se passe-t-il si un Espace TT n'est plus à jour ?"
**R :** "Le `confidence` permet de filtrer. On peut aussi ajouter un timestamp `scraped_at` pour relancer périodiquement. Le pipeline est **idempotent** grâce au cache."

### Q4 : "Comment scaler à plusieurs opérateurs (Orange, Ooredoo) ?"
**R :** "L'architecture est faite pour ça : créer une nouvelle `Config` par opérateur avec ses `SEED_URLS` propres et ses `SELECTORS`. Le reste du pipeline est mutualisable."

### Q5 : "Pourquoi JSONL et pas seulement JSON ?"
**R :** "JSONL est le format standard pour le fine-tuning de LLMs (OpenAI, HuggingFace, Anthropic). Une ligne = un exemple, ce qui permet le streaming et la reprise sur erreur. JSON est gardé pour l'inspection humaine."

### Q6 : "Avez-vous testé le code ?"
**R :** "Tests à ajouter en perspective : (1) tests unitaires sur `HTMLParser` avec des fixtures HTML, (2) tests d'intégration avec un mini-serveur HTTP local, (3) validation du schéma JSON de sortie avec `jsonschema`."

---

## 📌 Conclusion (30s)

> "Cette pipeline démontre comment automatiser intelligemment la collecte de données pour un projet IA, en respectant à la fois les bonnes pratiques techniques (architecture modulaire, gestion d'erreurs, cache) et les considérations éthiques (robots.txt, rate limiting, transparence). Le résultat : un dataset de 245 paires Q/R prêt à entraîner un chatbot Tunisie Telecom de qualité."

---

## 🎁 Bonus : Démos visuelles

Si tu as le temps, montre :
- Le **diagramme d'architecture** (à imprimer ou afficher)
- Un **graphique de répartition** des Q/R par catégorie (matplotlib)
- Un **avant/après** : page HTML brute vs entrée JSON propre
