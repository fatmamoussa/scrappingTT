#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 PIPELINE DE SCRAPING - TUNISIE TELECOM v2.1 (FIXED)
================================================================================
 Corrections v2.1 :
   - Parser de tableaux HTML structuré (thead/tbody/tr/td)
   - Regex de prix stricts (évite les artefacts 000 DT, 700 DT)
   - Nettoyage de texte amélioré pour les tableaux
   - Déduplication des prix extraits
   - Extraction contextuelle : prix lié à son libellé dans le tableau
================================================================================
"""

import re
import json
import time
import logging
import hashlib
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Optional, Set, Tuple
from dataclasses import dataclass, asdict, field

import requests
import urllib3
from bs4 import BeautifulSoup, Tag
from urllib.robotparser import RobotFileParser

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ============================================================================
# 1. CONFIGURATION
# ============================================================================

class Config:
    BASE_URL = "https://www.tunisietelecom.tn"
    ESHOP_URL = "https://eshop.tunisietelecom.tn"
    SITEMAP_URLS = [
        "https://www.tunisietelecom.tn/sitemap.xml",
        "https://www.tunisietelecom.tn/sitemap_index.xml",
    ]

    USER_AGENT = "TT-ChatbotResearch/2.1 (PFE Academic Project; contact@example.tn)"
    REQUEST_DELAY = 2.0
    REQUEST_TIMEOUT = 15
    MAX_RETRIES = 3
    RETRY_BACKOFF = 3
    MAX_PAGES = 120

    CACHE_DIR = Path("./cache_html")
    OUTPUT_DIR = Path("./output")
    LOG_FILE = Path("./scraping_v2.log")

    RELEVANT_KEYWORDS = [
        "particulier", "mobile", "internet", "fixe", "offre", "forfait",
        "prepay", "postpay", "roaming", "international", "entreprise",
        "business", "assistance", "paiement", "recharge", "divertissement",
        "waffi", "rapido", "box5g", "netbox", "mobiref", "trankil",
        "ohmega", "telecomoney", "ttcash", "mytt", "portabilite",
        "mouzikti", "smartroaming", "passroaming", "corporate", "smsplus",
        "4g", "5g", "fibre", "adsl", "vdsl", "passetudiant", "hadranet",
        "facture", "agence", "contact", "faq", "aide", "support",
    ]

    SEED_URLS = {
        "mobile_prepaid": [
            "/particulier/mobile/offres-prepayees/trankil/",
            "/particulier/mobile/offres-prepayees/passetudiant/",
            "/particulier/mobile/offres-prepayees/hadranet/",
            "/particulier/mobile/offres-prepayees/",
        ],
        "mobile_postpaid": [
            "/particulier/mobile/offres-a-facture/forfaitsohmega/",
            "/particulier/mobile/offres-a-facture/forfaitsohlavoix/",
            "/particulier/mobile/offres-a-facture/",
        ],
        "internet_mobile": [
            "/particulier/mobile/internet-mobile/forfaitspartages/",
            "/particulier/mobile/internet-mobile/",
        ],
        "internet_fixe": [
            "/particulier/fixe-internet/offres/waffi/",
            "/particulier/fixe-internet/offres/lafibrerapido/",
            "/particulier/fixe-internet/offres/box5gtt/",
            "/particulier/fixe-internet/offres/netboxtt/",
            "/particulier/fixe-internet/offres/mobirifprepaye/",
            "/particulier/fixe-internet/offres/mobirifpostpaye/",
            "/particulier/fixe-internet/",
        ],
        "roaming": [
            "/particulier/mobile/international-roaming/roaming/",
            "/particulier/mobile/international-roaming/smartroaming/",
            "/particulier/mobile/international-roaming/passroamingdata/",
            "/particulier/mobile/international-roaming/passpartout/",
            "/particulier/mobile/international-roaming/linternational/",
            "/particulier/mobile/international-roaming/",
        ],
        "entreprise": [
            "/entreprise/business-solutions/",
            "/entreprise/business-solutions/mobile/corporate/privilege/",
            "/entreprise/business-solutions/mobile/services/smsplus/",
            "/entreprise/",
        ],
        "vas": [
            "/particulier/divertissement/musique-vod/mouzikti/",
            "/particulier/mobile/options-services/mytt/",
            "/particulier/mobile/options-services/portabilite/",
            "/particulier/mobile/options-services/codes-des-services/",
            "/particulier/mobile/options-services/",
            "/particulier/divertissement/",
        ],
        "payment": [
            "/particulier/assistance/paiement-recharges/telecomoney/",
            "/particulier/assistance/paiement-recharges/ttcashfixe/",
            "/particulier/assistance/paiement-recharges/rechargettcash/",
            "/particulier/assistance/paiement-recharges/",
            "/particulier/assistance/",
        ],
        "general": [
            "/particulier/",
            "/particulier/mobile/",
            "/particulier/fixe-internet/",
        ],
    }


# ============================================================================
# 2. LOGGING
# ============================================================================

def setup_logger(log_file: Path) -> logging.Logger:
    logger = logging.getLogger("TT_Scraper_v2")
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-7s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger


# ============================================================================
# 3. STRUCTURES DE DONNÉES
# ============================================================================

@dataclass
class ScrapedPage:
    url: str
    category: str
    title: str
    content: str
    metadata: Dict = field(default_factory=dict)
    scraped_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class QAEntry:
    id: str
    question: str
    answer: str
    category: str
    sub_category: str
    tags: List[str]
    source_url: str
    confidence: float = 1.0

    def to_dict(self) -> Dict:
        return asdict(self)


# ============================================================================
# 4. ROBOTS.TXT
# ============================================================================

class RobotsChecker:
    def __init__(self, base_url: str, user_agent: str, logger: logging.Logger):
        self.user_agent = user_agent
        self.logger = logger
        self.rp = RobotFileParser()
        self._robots_loaded = False

        robots_url = urljoin(base_url, "/robots.txt")
        try:
            resp = requests.get(robots_url, timeout=10, verify=False,
                                headers={"User-Agent": user_agent})
            resp.raise_for_status()
            lines = resp.text.splitlines(keepends=True)
            self.rp.set_url(robots_url)
            self.rp.parse(lines)
            self._robots_loaded = True
            self.logger.info(f"robots.txt chargé : {robots_url}")
        except Exception as e:
            self.logger.warning(f"robots.txt inaccessible : {e} → toutes URLs autorisées")

    def can_fetch(self, url: str) -> bool:
        if not self._robots_loaded:
            return True
        try:
            return self.rp.can_fetch(self.user_agent, url)
        except Exception:
            return True


# ============================================================================
# 5. HTTP FETCHER
# ============================================================================

class HTTPFetcher:
    def __init__(self, config: Config, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.session = requests.Session()
        self.session.verify = False
        self.session.headers.update({
            "User-Agent": config.USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "fr-FR,fr;q=0.9,ar;q=0.8,en;q=0.7",
        })
        config.CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, url: str) -> Path:
        h = hashlib.md5(url.encode()).hexdigest()
        return self.config.CACHE_DIR / f"{h}.html"

    def fetch(self, url: str, use_cache: bool = True) -> Optional[str]:
        cache_file = self._cache_path(url)
        if use_cache and cache_file.exists():
            self.logger.info(f"  [CACHE] {url}")
            return cache_file.read_text(encoding='utf-8')

        for attempt in range(1, self.config.MAX_RETRIES + 1):
            try:
                self.logger.info(f"  [FETCH {attempt}/{self.config.MAX_RETRIES}] {url}")
                response = self.session.get(url, timeout=self.config.REQUEST_TIMEOUT,
                                            allow_redirects=True)
                response.raise_for_status()
                response.encoding = response.apparent_encoding
                cache_file.write_text(response.text, encoding='utf-8')
                time.sleep(self.config.REQUEST_DELAY)
                return response.text
            except requests.exceptions.HTTPError as e:
                self.logger.warning(f"  HTTP {e.response.status_code}: {url}")
                if e.response.status_code in [404, 403, 410]:
                    return None
            except requests.exceptions.RequestException as e:
                self.logger.warning(f"  Erreur réseau (essai {attempt}): {e}")
            time.sleep(self.config.RETRY_BACKOFF * attempt)

        self.logger.error(f"  ÉCHEC : {url}")
        return None


# ============================================================================
# 6. CRAWLEUR SITEMAP + LIENS INTERNES
# ============================================================================

class SitemapCrawler:
    def __init__(self, config: Config, fetcher: HTTPFetcher, logger: logging.Logger):
        self.config = config
        self.fetcher = fetcher
        self.logger = logger

    def get_urls_from_sitemap(self) -> Dict[str, str]:
        urls = {}
        for sitemap_url in self.config.SITEMAP_URLS:
            self.logger.info(f"[SITEMAP] Lecture : {sitemap_url}")
            try:
                resp = requests.get(sitemap_url, timeout=15, verify=False,
                                    headers={"User-Agent": self.config.USER_AGENT})
                if resp.status_code != 200:
                    continue

                root = ET.fromstring(resp.content)
                ns = {'sm': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

                for sitemap in root.findall('sm:sitemap', ns):
                    loc = sitemap.find('sm:loc', ns)
                    if loc is not None:
                        sub_urls = self._parse_sitemap_url(loc.text)
                        urls.update(sub_urls)

                for url_elem in root.findall('sm:url', ns):
                    loc = url_elem.find('sm:loc', ns)
                    if loc is not None:
                        category = self._classify_url(loc.text)
                        if category:
                            urls[loc.text] = category

                self.logger.info(f"  → {len(urls)} URLs trouvées dans le sitemap")
                break

            except Exception as e:
                self.logger.warning(f"  Sitemap inaccessible : {e}")

        return urls

    def _parse_sitemap_url(self, sitemap_url: str) -> Dict[str, str]:
        urls = {}
        try:
            resp = requests.get(sitemap_url, timeout=15, verify=False,
                                headers={"User-Agent": self.config.USER_AGENT})
            if resp.status_code != 200:
                return urls
            root = ET.fromstring(resp.content)
            ns = {'sm': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
            for url_elem in root.findall('sm:url', ns):
                loc = url_elem.find('sm:loc', ns)
                if loc is not None:
                    category = self._classify_url(loc.text)
                    if category:
                        urls[loc.text] = category
        except Exception:
            pass
        return urls

    def get_internal_links(self, html: str, base_url: str) -> List[str]:
        soup = BeautifulSoup(html, "html.parser")
        links = []
        base_domain = urlparse(self.config.BASE_URL).netloc

        for a in soup.find_all('a', href=True):
            href = a['href'].strip()
            full_url = urljoin(base_url, href)
            parsed = urlparse(full_url)

            if parsed.netloc == base_domain and parsed.scheme in ['http', 'https']:
                clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
                if clean_url.endswith('/') or '.' not in parsed.path.split('/')[-1]:
                    if self._is_relevant(clean_url):
                        links.append(clean_url)

        return list(set(links))

    def _is_relevant(self, url: str) -> bool:
        url_lower = url.lower()
        return any(kw in url_lower for kw in self.config.RELEVANT_KEYWORDS)

    def _classify_url(self, url: str) -> Optional[str]:
        url_lower = url.lower()

        if any(ext in url_lower for ext in ['.jpg', '.png', '.css', '.js', '.pdf',
                                             '/wp-admin', '/login', '#', 'mailto:']):
            return None

        if not self._is_relevant(url):
            return None

        if any(k in url_lower for k in ['prepay', 'trankil', 'passetudiant', 'hadranet']):
            return 'mobile_prepaid'
        elif any(k in url_lower for k in ['facture', 'ohmega', 'postpay', 'ohlavoix']):
            return 'mobile_postpaid'
        elif 'roaming' in url_lower or 'international' in url_lower:
            return 'roaming'
        elif any(k in url_lower for k in ['fixe', 'waffi', 'rapido', 'box5g', 'netbox',
                                           'mobiref', 'adsl', 'fibre', 'vdsl']):
            return 'internet_fixe'
        elif any(k in url_lower for k in ['internet-mobile', 'forfait']):
            return 'internet_mobile'
        elif any(k in url_lower for k in ['entreprise', 'business', 'corporate', 'smsplus']):
            return 'entreprise'
        elif any(k in url_lower for k in ['paiement', 'recharge', 'telecomoney', 'ttcash']):
            return 'payment'
        elif any(k in url_lower for k in ['divertissement', 'mouzikti', 'mytt',
                                           'portabilite', 'option', 'service']):
            return 'vas'
        elif any(k in url_lower for k in ['assistance', 'aide', 'faq', 'contact', 'agence']):
            return 'support'
        elif 'particulier' in url_lower or 'mobile' in url_lower:
            return 'general'

        return None


# ============================================================================
# 7. PARSER HTML — CORRIGÉ v2.1
# ============================================================================

class HTMLParser:
    """
    Corrections v2.1 :
    - parse_tables() : extrait les tableaux HTML sous forme structurée (label: valeur)
    - _extract_prices() : regex stricts qui évitent les artefacts de tableau
    - _clean_text() : normalise les séparateurs de cellules
    - Le contenu des tableaux est intégré proprement dans le texte de la page
    """

    SELECTORS = {
        "title": ["h1", "h2.title", "div.page-title", ".entry-title", ".offer-title"],
        "main_content": ["div.content", "main", "article", "section.offer-detail",
                         ".page-content", ".entry-content", "div.container"],
        "price": ["span.price", "p.product-price", "span.amount", ".tarif", ".prix"],
        "description": ["div.description", "p.lead", "div.offer-description", ".intro"],
        "features": ["ul.features li", "div.benefits li", "ul.advantages li",
                     ".caracteristiques li", ".avantages li", "ul li"],
    }

    def __init__(self, logger: logging.Logger):
        self.logger = logger

    def parse(self, html: str, url: str, category: str) -> Optional[ScrapedPage]:
        if not html:
            return None
        soup = BeautifulSoup(html, "html.parser")

        # Supprimer les éléments inutiles AVANT le parsing
        for tag in soup(["script", "style", "nav", "footer", "header",
                         "iframe", "noscript"]):
            tag.decompose()

        # FIX v2.2 : supprimer les sliders, breadcrumbs, menus, boutons de navigation
        for tag in soup.find_all(True, class_=lambda c: c and any(
                kw in ' '.join(c).lower() for kw in [
                    'breadcrumb', 'slider', 'carousel', 'menu', 'navbar',
                    'pagination', 'prev', 'next', 'swiper', 'banner',
                    'sidebar', 'widget', 'cookie', 'popup', 'modal',
                    'back-to-top', 'social', 'share', 'related'
                ])):
            tag.decompose()

        # Supprimer les liens "Previous / Next" orphelins
        for tag in soup.find_all(['a', 'button', 'span'],
                                  string=re.compile(r'^(Previous|Next|Prev|Suivant|Précédent)$', re.I)):
            tag.decompose()

        title = self._extract_title(soup)

        # --- NOUVEAU : parser les tableaux AVANT d'extraire le texte brut ---
        table_data = self._parse_tables(soup)

        content = self._extract_main_content(soup, table_data)
        metadata = self._extract_metadata(soup, table_data)

        if not content or len(content) < 80:
            self.logger.warning(
                f"  Contenu insuffisant ({len(content) if content else 0} chars) : {url}")
            return None

        # FIX v2.2 : rejeter les pages dont le contenu ressemble à de la navigation
        nav_artifacts = ['Previous Next', 'Plan du site', 'Besoin d\'aide ? Appeler le']
        if any(a in content[:200] for a in nav_artifacts):
            self.logger.warning(f"  Contenu navigation détecté, page ignorée : {url}")
            return None

        return ScrapedPage(url=url, category=category, title=title,
                           content=content, metadata=metadata)

    # ------------------------------------------------------------------
    # NOUVEAU : extraction structurée des tableaux HTML
    # ------------------------------------------------------------------

    def _parse_tables(self, soup: BeautifulSoup) -> List[Dict]:
        """
        Parse tous les <table> de la page et retourne une liste de dicts.

        FIX v2.2 : gestion colspan/rowspan.
        BeautifulSoup ne développe pas ces attributs automatiquement → les lignes
        avec des cellules fusionnées apparaissaient "sparse" (ex: ligne à 2 valeurs
        sur un tableau à 7 colonnes). On aligne maintenant chaque ligne sur la
        largeur réelle du tableau en dupliquant les valeurs colspan/rowspan.
        """
        tables_data = []

        for table in soup.find_all("table"):
            headers = []
            rows = []

            # En-têtes (thead > tr > th)
            thead = table.find("thead")
            if thead:
                header_cells = thead.find_all(["th", "td"])
                headers = [self._cell_text(c) for c in header_cells if self._cell_text(c)]

            n_cols = len(headers)

            # Lignes de données avec expansion colspan/rowspan
            tbody = table.find("tbody") or table
            # Tracker rowspan : col_idx → (valeur, lignes_restantes)
            rowspan_tracker: dict = {}

            for tr in tbody.find_all("tr"):
                raw_cells = tr.find_all(["td", "th"])
                # Largeur cible de la ligne
                max_col = n_cols if n_cols else sum(
                    int(c.get("colspan", 1)) for c in raw_cells
                )
                row: list = []
                raw_idx = 0
                col_pos = 0

                while col_pos < max_col:
                    # Injecter la valeur en rowspan des lignes précédentes
                    if col_pos in rowspan_tracker:
                        val, remaining = rowspan_tracker[col_pos]
                        row.append(val)
                        if remaining > 1:
                            rowspan_tracker[col_pos] = (val, remaining - 1)
                        else:
                            del rowspan_tracker[col_pos]
                        col_pos += 1
                        continue

                    if raw_idx >= len(raw_cells):
                        row.append("")
                        col_pos += 1
                        continue

                    cell = raw_cells[raw_idx]
                    raw_idx += 1
                    cell_text = self._cell_text(cell)
                    colspan = int(cell.get("colspan", 1))
                    rowspan = int(cell.get("rowspan", 1))

                    for span_i in range(colspan):
                        target_col = col_pos + span_i
                        row.append(cell_text)
                        if rowspan > 1:
                            rowspan_tracker[target_col] = (cell_text, rowspan - 1)

                    col_pos += colspan

                non_empty = [c for c in row if c]
                if non_empty:
                    rows.append(row)

            if not rows:
                continue

            if not n_cols and rows:
                n_cols = max(len(r) for r in rows)

            # Représentation textuelle propre : supprimer les cellules vides en fin de ligne
            text_lines = []
            if headers:
                text_lines.append(" | ".join(h for h in headers if h))
            for row in rows:
                trimmed = row[:]
                while trimmed and not trimmed[-1]:
                    trimmed.pop()
                if trimmed:
                    text_lines.append(" | ".join(trimmed))
            table_text = "\n".join(text_lines)

            all_cell_values = [c for row in rows for c in row]
            table_prices = self._extract_prices_from_cells(all_cell_values)

            tables_data.append({
                "headers": headers,
                "rows": rows,
                "text": table_text,
                "prices": table_prices,
            })

        return tables_data

    @staticmethod
    def _cell_text(cell: Tag) -> str:
        """Extrait le texte d'une cellule de tableau, nettoyé.
        
        FIX v2.2 : suppression des caractères invisibles Unicode
        (zéro-width space \u200b, soft hyphen \u00ad, NBSP \u00a0, etc.)
        qui polluaient les réponses générées.
        """
        if cell is None:
            return ""
        # Remplacer les <br> par des espaces
        for br in cell.find_all("br"):
            br.replace_with(" ")
        text = cell.get_text(separator=" ", strip=True)
        # Supprimer les caractères invisibles et zéro-largeur
        _INVISIBLE = ['\u200b', '\u200c', '\u200d', '\u00ad', '\u200e', '\u200f',
                      '\ufeff', '\u00a0']
        for ch in _INVISIBLE:
            text = text.replace(ch, '')
        # Normaliser les espaces multiples
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    # ------------------------------------------------------------------
    # CORRECTION PRINCIPALE : extraction de prix stricts
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_prices_from_cells(cells: List[str]) -> List[str]:
        """
        Extrait les prix depuis des cellules de tableau déjà isolées.
        Chaque cellule est validée individuellement → pas d'artefacts de concaténation.

        Règles de validation d'un prix :
        - Montant monétaire : X,XXX DT ou X.XXX TND (séparateur décimal obligatoire
          ou ≥ 2 chiffres avant l'unité)
        - Volume de données : X Go / X Mo (entier)
        - Durée : X minutes / X heures
        - Quantité SMS/MMS : entier + unité
        """
        PRICE_PATTERNS = [
            # Montants monétaires : DOIT avoir séparateur décimal OU être ≥ 3 chiffres
            # Exemples valides : 1,500 DT | 12,000 DT | 0,700 TND | 1500 millimes
            # Exemples INVALIDES : 000 DT | 700 DT (fragments)
            r'\d{1,4}[,\.]\d{3}\s*(?:DT|TND|dinar[s]?)\b',   # 1,500 DT | 12.000 TND
            r'\d{1,4}[,\.]\d{1,2}\s*(?:DT|TND|dinar[s]?)\b',  # 0,700 DT | 1.5 DT
            r'\d{4,}\s*(?:millime[s]?)\b',                      # 1500 millimes
            r'\d{1,4}[,\.]\d{1,2}\s*(?:DT|TND)\b',
            # Données : entier suivi directement de l'unité (pas de fragments)
            r'\b\d{1,4}\s*Go\b',
            r'\b\d{1,4}\s*Mo\b',
            r'\b\d{1,4}\s*GB\b',
            r'\b\d{1,4}\s*MB\b',
            # Durées
            r'\b\d{1,4}\s*(?:minutes?|min)\b',
            r'\b\d{1,4}\s*(?:heures?|h)\b',
            # SMS/MMS
            r'\b\d{1,5}\s*(?:SMS|MMS)\b',
        ]

        found = set()
        for cell in cells:
            cell = cell.strip()
            if not cell:
                continue
            for pattern in PRICE_PATTERNS:
                matches = re.findall(pattern, cell, re.IGNORECASE)
                for m in matches:
                    m_clean = re.sub(r'\s+', ' ', m.strip())
                    found.add(m_clean)

        return sorted(found)

    @staticmethod
    def _extract_prices_from_text(text: str) -> List[str]:
        """
        Extraction de prix depuis du texte libre (contenu de la page hors tableaux).
        Patterns stricts : le montant doit être clairement délimité par des espaces
        ou des ponctuations, et avoir un format reconnaissable.
        """
        PRICE_PATTERNS = [
            # Monétaire avec décimale
            r'(?<!\d)\d{1,4}[,\.]\d{3}\s*(?:DT|TND|dinar[s]?)\b',
            r'(?<!\d)\d{1,4}[,\.]\d{1,2}\s*(?:DT|TND|dinar[s]?)\b',
            r'(?<!\d)\d{4,6}\s*(?:millime[s]?)\b',
            # Données
            r'\b\d{1,4}\s*Go\b',
            r'\b\d{1,4}\s*Mo\b',
            r'\b\d{1,4}\s*GB\b',
            # Durées
            r'\b\d{1,4}\s*(?:minutes?|min)\b',
            r'\b\d{1,4}\s*(?:heures?|h)\b',
            # SMS
            r'\b\d{1,5}\s*(?:SMS|MMS)\b',
        ]
        found = set()
        for pattern in PRICE_PATTERNS:
            for m in re.findall(pattern, text, re.IGNORECASE):
                found.add(re.sub(r'\s+', ' ', m.strip()))
        return sorted(found)

    @staticmethod
    def _extract_ussd(text: str) -> List[str]:
        return list(set(re.findall(r'\*\d+(?:\*\d+)*#', text)))

    @staticmethod
    def _extract_validity(text: str) -> List[str]:
        patterns = [
            r'\d+\s*(?:jour[s]?|mois|semaine[s]?|heure[s]?)\b',
            r'(?:valable|validité)[^.]{0,50}',
        ]
        found = []
        for pattern in patterns:
            found.extend(re.findall(pattern, text, re.IGNORECASE))
        return list(set(found))[:5]

    # ------------------------------------------------------------------
    # Extraction du contenu principal
    # ------------------------------------------------------------------

    def _extract_main_content(self, soup: BeautifulSoup,
                               table_data: List[Dict]) -> str:
        contents = []
        seen = set()

        for selector in self.SELECTORS["main_content"]:
            for el in soup.select(selector):
                # Extraire le texte en ignorant les tableaux (déjà traités)
                text = self._element_text_no_tables(el)
                if text and len(text) > 50 and text not in seen:
                    seen.add(text)
                    contents.append(text)

        if not contents and soup.body:
            contents.append(self._element_text_no_tables(soup.body))

        # Ajouter la représentation textuelle des tableaux
        for td in table_data:
            if td["text"] and td["text"] not in seen:
                contents.append(f"[Tableau]\n{td['text']}")

        return " ".join(contents[:6])

    @staticmethod
    def _element_text_no_tables(element) -> str:
        """Extrait le texte d'un élément en excluant les <table> (évite la concaténation brute)."""
        # Cloner l'élément pour ne pas modifier le DOM
        import copy
        el_copy = copy.copy(element)
        # Supprimer les tableaux du clone
        for table in element.find_all("table"):
            table_copy = el_copy.find("table")  # trouve le premier
            if table_copy:
                table_copy.decompose()

        text = element.get_text(separator=" ", strip=True)
        # Nettoyer
        text = re.sub(r'[\r\n\t]+', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def _extract_metadata(self, soup: BeautifulSoup, table_data: List[Dict]) -> Dict:
        meta = {"prices": [], "features": [], "ussd_codes": [], "validity": [],
                "table_summary": []}

        # Prix depuis les tableaux (fiables)
        table_prices = set()
        for td in table_data:
            table_prices.update(td["prices"])
            if td["rows"]:
                # Résumé lisible du tableau pour les réponses
                summary_lines = []
                if td["headers"]:
                    summary_lines.append(" | ".join(td["headers"]))
                for row in td["rows"][:10]:  # max 10 lignes
                    summary_lines.append(" | ".join(row))
                meta["table_summary"].append("\n".join(summary_lines))

        # Prix depuis le texte libre (hors tableaux)
        full_text = soup.get_text(" ", strip=True)
        text_prices = self._extract_prices_from_text(full_text)

        # Fusionner en privilégiant les prix de tableaux (plus fiables)
        all_prices = list(table_prices) + [p for p in text_prices if p not in table_prices]
        meta["prices"] = all_prices[:20]

        # USSD
        meta["ussd_codes"] = self._extract_ussd(full_text)

        # Validité
        meta["validity"] = self._extract_validity(full_text)

        # Features depuis les listes
        seen_features = set()
        for selector in self.SELECTORS["features"]:
            for li in soup.select(selector):
                feature = self._cell_text(li)
                if feature and 5 < len(feature) < 200 and feature not in seen_features:
                    seen_features.add(feature)
                    meta["features"].append(feature)

        return meta

    def _extract_title(self, soup: BeautifulSoup) -> str:
        for selector in self.SELECTORS["title"]:
            element = soup.select_one(selector)
            if element:
                return self._cell_text(element)
        title_tag = soup.find("title")
        return self._cell_text(title_tag) if title_tag else "Sans titre"

    @staticmethod
    def _clean_text(text: str) -> str:
        if not text:
            return ""
        text = re.sub(r'[\r\n\t]+', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()


# ============================================================================
# 8. GÉNÉRATEUR Q/R ENRICHI
# ============================================================================

class QAGenerator:
    TEMPLATES_BY_TYPE = {
        "description": [
            "Qu'est-ce que {entity} ?",
            "Pouvez-vous me décrire l'offre {entity} ?",
            "À quoi sert {entity} ?",
            "Comment fonctionne {entity} ?",
            "Donnez-moi des informations sur {entity}.",
            "Quelles sont les caractéristiques de {entity} ?",
            "Présentez-moi l'offre {entity} de Tunisie Telecom.",
            "Que propose {entity} comme services ?",
            "Expliquez-moi ce qu'est {entity}.",
            "Quels sont les détails de l'offre {entity} ?",
        ],
        "prix": [
            "Combien coûte {entity} ?",
            "Quel est le tarif de {entity} ?",
            "Quel est le prix de {entity} ?",
            "Quel est l'abonnement mensuel de {entity} ?",
            "Quelle est la redevance de {entity} ?",
            "Est-ce que {entity} est payant ?",
            "Quels sont les frais de {entity} ?",
            "Combien dois-je payer pour {entity} ?",
        ],
        "souscription": [
            "Comment souscrire à {entity} ?",
            "Comment m'abonner à {entity} ?",
            "Où puis-je acheter {entity} ?",
            "Comment activer {entity} ?",
            "Quelle est la procédure pour s'inscrire à {entity} ?",
            "Comment bénéficier de {entity} ?",
            "Comment commander {entity} ?",
            "Par quel moyen puis-je souscrire à {entity} ?",
        ],
        "resiliation": [
            "Comment résilier {entity} ?",
            "Comment désactiver {entity} ?",
            "Comment annuler mon abonnement à {entity} ?",
            "Comment se désabonner de {entity} ?",
            "Comment arrêter {entity} ?",
            "Quelle est la procédure pour quitter {entity} ?",
        ],
        "avantages": [
            "Quels sont les avantages de {entity} ?",
            "Pourquoi choisir {entity} ?",
            "Qu'est-ce qui rend {entity} intéressant ?",
            "Quels sont les points forts de {entity} ?",
            "Que gagne-t-on avec {entity} ?",
        ],
        "eligibilite": [
            "Qui peut bénéficier de {entity} ?",
            "Suis-je éligible à {entity} ?",
            "Quelles sont les conditions pour {entity} ?",
            "Est-ce que {entity} est disponible pour tous ?",
            "À qui s'adresse {entity} ?",
            "Quelles sont les conditions d'accès à {entity} ?",
        ],
        "validite": [
            "Quelle est la durée de validité de {entity} ?",
            "Combien de temps dure {entity} ?",
            "Pendant combien de temps est valable {entity} ?",
            "Est-ce que {entity} est renouvelable automatiquement ?",
            "Quand expire {entity} ?",
        ],
        "ussd": [
            "Quel est le code USSD pour {entity} ?",
            "Comment activer {entity} par code ?",
            "Quel numéro composer pour {entity} ?",
            "Comment vérifier {entity} via USSD ?",
        ],
        "problemes": [
            "Que faire si {entity} ne fonctionne pas ?",
            "J'ai un problème avec {entity}, qui contacter ?",
            "Comment signaler un problème avec {entity} ?",
            "{entity} est-il disponible 24h/24 ?",
            "Comment contacter le support pour {entity} ?",
        ],
        "comparaison": [
            "Quelle est la différence entre {entity} et les autres offres ?",
            "Comment {entity} se compare-t-il aux offres concurrentes ?",
            "{entity} est-il mieux que les autres forfaits TT ?",
        ],
        "recharge": [
            "Comment recharger {entity} ?",
            "Quels sont les modes de recharge pour {entity} ?",
            "Où puis-je recharger {entity} ?",
            "Peut-on recharger {entity} en ligne ?",
        ],
        "couverture": [
            "Quelle est la couverture de {entity} ?",
            "{entity} fonctionne-t-il dans toute la Tunisie ?",
            "{entity} est-il disponible dans ma région ?",
            "Dans quelles zones fonctionne {entity} ?",
        ],
    }

    GENERIC_ANSWERS = {
        "souscription": (
            "Pour souscrire à {entity}, vous pouvez : "
            "(1) Visiter l'Espace TT le plus proche, "
            "(2) Commander en ligne sur eshop.tunisietelecom.tn, "
            "(3) Appeler le service client au 1298 (50 millimes/appel), "
            "(4) Utiliser l'application MyTT disponible sur App Store et Google Play."
        ),
        "resiliation": (
            "Pour désactiver {entity}, composez le code de désactivation correspondant "
            "depuis votre mobile TT, ou contactez le service client au 1298. "
            "Vous pouvez également vous rendre dans un Espace TT."
        ),
        "problemes": (
            "En cas de problème avec {entity}, contactez le service client Tunisie Telecom "
            "au 1298 (disponible 24h/24, 7j/7), signalez votre problème sur "
            "www.tunisietelecom.tn, ou rendez-vous dans l'Espace TT le plus proche."
        ),
        "recharge": (
            "Vous pouvez recharger {entity} via : TTcash (paiement mobile), "
            "les points de vente agréés TT, la boutique en ligne eshop.tunisietelecom.tn, "
            "ou l'application MyTT."
        ),
        "couverture": (
            "{entity} est disponible dans les zones couvertes par le réseau "
            "Tunisie Telecom. TT dispose d'une couverture 4G/5G dans les principales "
            "villes et d'une couverture 3G/2G étendue sur l'ensemble du territoire tunisien."
        ),
        "comparaison": (
            "{entity} est une offre Tunisie Telecom conçue pour répondre à des besoins "
            "spécifiques. Pour comparer avec d'autres offres TT, consultez la page des "
            "offres sur www.tunisietelecom.tn ou contactez le 1298 pour un conseil personnalisé."
        ),
    }

    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.id_counter = 0
        self._seen_questions: Set[str] = set()

    def _generate_id(self) -> str:
        self.id_counter += 1
        return f"TT-{self.id_counter:05d}"

    def generate_from_page(self, page: ScrapedPage) -> List[QAEntry]:
        entries = []
        entity = self._extract_entity_name(page.title)

        if not entity or len(entity) < 3:
            return entries

        base_answer = self._build_base_answer(page, entity)
        tags = self._generate_tags(entity, page.category)

        for template in self.TEMPLATES_BY_TYPE["description"][:6]:
            self._add_entry(entries, template, entity, base_answer, page, tags)

        # FIX v2.2 : limiter Q/R par page pour éviter la sur-représentation
        MAX_QA_PER_TYPE = 3  # max 3 questions par type au lieu de toutes

        if page.metadata.get("prices"):
            price_answer = self._build_price_answer(page, entity)
            for template in self.TEMPLATES_BY_TYPE["prix"][:MAX_QA_PER_TYPE]:
                self._add_entry(entries, template, entity, price_answer, page,
                                tags + ["prix", "tarif"])

        sub_answer = self.GENERIC_ANSWERS["souscription"].format(entity=entity)
        for template in self.TEMPLATES_BY_TYPE["souscription"][:MAX_QA_PER_TYPE]:
            self._add_entry(entries, template, entity, sub_answer, page,
                            tags + ["souscription", "activation"])

        res_answer = self.GENERIC_ANSWERS["resiliation"].format(entity=entity)
        for template in self.TEMPLATES_BY_TYPE["resiliation"][:MAX_QA_PER_TYPE]:
            self._add_entry(entries, template, entity, res_answer, page,
                            tags + ["résiliation", "désactivation"])

        if page.metadata.get("features"):
            adv_answer = self._build_features_answer(page, entity)
            for template in self.TEMPLATES_BY_TYPE["avantages"][:MAX_QA_PER_TYPE]:
                self._add_entry(entries, template, entity, adv_answer, page,
                                tags + ["avantages"])

        for template in self.TEMPLATES_BY_TYPE["eligibilite"][:MAX_QA_PER_TYPE]:
            elig_answer = (f"{entity} est disponible pour les abonnés Tunisie Telecom. "
                           f"Pour vérifier votre éligibilité spécifique, contactez le 1298 "
                           f"ou consultez {page.url}")
            self._add_entry(entries, template, entity, elig_answer, page,
                            tags + ["éligibilité"])

        if page.metadata.get("validity"):
            val_answer = self._build_validity_answer(page, entity)
            for template in self.TEMPLATES_BY_TYPE["validite"][:MAX_QA_PER_TYPE]:
                self._add_entry(entries, template, entity, val_answer, page,
                                tags + ["validité", "durée"])

        for ussd in page.metadata.get("ussd_codes", [])[:2]:
            for template in self.TEMPLATES_BY_TYPE["ussd"][:2]:
                ussd_answer = (f"Pour {entity}, composez le {ussd} depuis votre "
                               f"téléphone Tunisie Telecom.")
                self._add_entry(entries, template, entity, ussd_answer, page,
                                tags + ["ussd", "code"])

        prob_answer = self.GENERIC_ANSWERS["problemes"].format(entity=entity)
        for template in self.TEMPLATES_BY_TYPE["problemes"][:MAX_QA_PER_TYPE]:
            self._add_entry(entries, template, entity, prob_answer, page,
                            tags + ["support", "problème"])

        if page.category in ['payment', 'mobile_prepaid', 'mobile_postpaid', 'general']:
            rech_answer = self.GENERIC_ANSWERS["recharge"].format(entity=entity)
            for template in self.TEMPLATES_BY_TYPE["recharge"][:MAX_QA_PER_TYPE]:
                self._add_entry(entries, template, entity, rech_answer, page,
                                tags + ["recharge"])

        cov_answer = self.GENERIC_ANSWERS["couverture"].format(entity=entity)
        for template in self.TEMPLATES_BY_TYPE["couverture"][:MAX_QA_PER_TYPE]:
            self._add_entry(entries, template, entity, cov_answer, page,
                            tags + ["couverture", "réseau"])

        comp_answer = self.GENERIC_ANSWERS["comparaison"].format(entity=entity)
        for template in self.TEMPLATES_BY_TYPE["comparaison"][:2]:
            self._add_entry(entries, template, entity, comp_answer, page,
                            tags + ["comparaison"])

        return entries

    def _add_entry(self, entries: List, template: str, entity: str,
                   answer: str, page: ScrapedPage, tags: List[str]):
        question = template.format(entity=entity)
        key = question.lower().strip()
        if key in self._seen_questions:
            return
        self._seen_questions.add(key)
        entries.append(QAEntry(
            id=self._generate_id(),
            question=question,
            answer=answer,
            category=page.category,
            sub_category=entity,
            tags=list(set(tags))[:8],
            source_url=page.url,
        ))

    def _build_base_answer(self, page: ScrapedPage, entity: str) -> str:
        """
        Construit la réponse de base.
        Si des tableaux ont été détectés, les inclut de façon structurée.
        """
        content = self._truncate_answer(page.content, 500)

        # Ajouter le résumé du premier tableau pertinent
        table_summaries = page.metadata.get("table_summary", [])
        if table_summaries:
            table_text = table_summaries[0][:400]
            if content:
                content = f"{content}\n\nDétails tarifaires :\n{table_text}"
            else:
                content = f"Détails de {entity} :\n{table_text}"

        if not content:
            return (f"{entity} est une offre Tunisie Telecom. "
                    f"Consultez {page.url} pour plus de détails.")

        return f"{content}\n\nPour plus d'informations : {page.url}"

    def _build_price_answer(self, page: ScrapedPage, entity: str) -> str:
        """
        Construit la réponse sur les prix.
        Utilise les tableaux si disponibles, sinon les prix extraits.
        """
        table_summaries = page.metadata.get("table_summary", [])
        prices = page.metadata.get("prices", [])

        if table_summaries:
            # Le tableau est la source de vérité pour les prix
            table_text = table_summaries[0][:600]
            return (
                f"Voici les tarifs de l'offre {entity} :\n\n"
                f"{table_text}\n\n"
                f"Pour les tarifs complets et à jour, consultez {page.url} "
                f"ou appelez le 1298."
            )
        elif prices:
            prices_str = " | ".join(prices[:8])
            return (
                f"L'offre {entity} propose les éléments tarifaires suivants : "
                f"{prices_str}. "
                f"Pour les tarifs complets et à jour, consultez {page.url} "
                f"ou appelez le 1298."
            )
        else:
            return (
                f"Pour connaître les tarifs de {entity}, consultez {page.url} "
                f"ou appelez le service client au 1298."
            )

    def _build_features_answer(self, page: ScrapedPage, entity: str) -> str:
        features = page.metadata.get("features", [])[:5]
        if not features:
            return f"{entity} propose plusieurs avantages. Consultez {page.url}."
        features_str = " ; ".join(features)
        return f"Les principaux avantages de {entity} sont : {features_str}."

    def _build_validity_answer(self, page: ScrapedPage, entity: str) -> str:
        validity = page.metadata.get("validity", [])[:3]
        if not validity:
            return f"La durée de validité de {entity} est précisée sur {page.url}."
        return (f"Concernant la validité de {entity} : {' | '.join(validity)}. "
                f"Pour les conditions exactes, consultez {page.url}.")

    @staticmethod
    def _extract_entity_name(title: str) -> str:
        title = re.sub(r'^(Tunisie Telecom\s*[-–|]\s*|Particulier\s*[-–|]\s*)', '', title)
        title = title.split('|')[0].split('-')[0].strip()
        return title[:60]

    @staticmethod
    def _generate_tags(entity: str, category: str) -> List[str]:
        tags = [category.lower().replace('_', ' '), "tunisie telecom", "tt"]
        words = re.findall(r'\b[A-Za-zÀ-ÿ]{4,}\b', entity.lower())
        stopwords = {"avec", "pour", "dans", "tous", "votre", "cette", "offre",
                     "telecom", "tunisie", "sans", "plus", "moins"}
        tags.extend([w for w in words if w not in stopwords])
        return list(set(tags))[:8]

    @staticmethod
    def _truncate_answer(text: str, max_chars: int = 500) -> str:
        if not text or len(text) <= max_chars:
            return text
        truncated = text[:max_chars]
        last_dot = truncated.rfind('.')
        if last_dot > max_chars * 0.6:
            return truncated[:last_dot + 1]
        return truncated + " [...]"


# ============================================================================
# 9. EXPORTEUR
# ============================================================================

class DatasetExporter:
    def __init__(self, output_dir: Path, logger: logging.Logger):
        self.output_dir = output_dir
        self.logger = logger
        output_dir.mkdir(parents=True, exist_ok=True)

    def export_json(self, entries: List[QAEntry], filename: str = "dataset_v2.json"):
        path = self.output_dir / filename
        data = {
            "metadata": {
                "source": "Tunisie Telecom (www.tunisietelecom.tn)",
                "version": "2.1",
                "generated_at": datetime.now().isoformat(),
                "total_entries": len(entries),
                "categories": list(set(e.category for e in entries)),
                "project": "PFE - Chatbot Service Client TT",
            },
            "entries": [e.to_dict() for e in entries]
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.logger.info(f"  [EXPORT] JSON : {path} ({len(entries)} entrées)")

    def export_jsonl(self, entries: List[QAEntry], filename: str = "dataset_v2.jsonl"):
        path = self.output_dir / filename
        # FIX v2.2 : déduplication globale — même réponse max 5 fois dans le dataset
        from collections import Counter
        answer_count: Counter = Counter()
        MAX_SAME_ANSWER = 5

        with open(path, "w", encoding="utf-8") as f:
            for entry in entries:
                answer_key = entry.answer[:100]  # signature de la réponse
                if answer_count[answer_key] >= MAX_SAME_ANSWER:
                    continue  # skip si la réponse est trop répétée
                answer_count[answer_key] += 1

                example = {
                    "messages": [
                        {"role": "user", "content": entry.question},
                        {"role": "assistant", "content": entry.answer}
                    ],
                    "metadata": {
                        "id": entry.id,
                        "category": entry.category,
                        "sub_category": entry.sub_category,
                        "tags": entry.tags,
                        "source": entry.source_url,
                        "confidence": entry.confidence,
                    }
                }
                f.write(json.dumps(example, ensure_ascii=False) + "\n")
        self.logger.info(f"  [EXPORT] JSONL : {path}")

    def export_stats(self, entries: List[QAEntry], pages_count: int,
                     filename: str = "stats_v2.json"):
        stats = {
            "total_qa_pairs": len(entries),
            "total_pages_scraped": pages_count,
            "avg_qa_per_page": round(len(entries) / max(pages_count, 1), 1),
            "by_category": {},
            "avg_answer_length": 0,
            "unique_sub_categories": len(set(e.sub_category for e in entries)),
        }
        for e in entries:
            stats["by_category"][e.category] = stats["by_category"].get(e.category, 0) + 1
        if entries:
            stats["avg_answer_length"] = round(
                sum(len(e.answer) for e in entries) / len(entries), 0)
        path = self.output_dir / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        self.logger.info(f"  [EXPORT] Stats : {path}")
        return stats


# ============================================================================
# 10. ORCHESTRATEUR v2.1
# ============================================================================

class TTScraperPipelineV2:
    def __init__(self, config: Config):
        self.config = config
        self.logger = setup_logger(config.LOG_FILE)
        self.robots = RobotsChecker(config.BASE_URL, config.USER_AGENT, self.logger)
        self.fetcher = HTTPFetcher(config, self.logger)
        self.crawler = SitemapCrawler(config, self.fetcher, self.logger)
        self.parser = HTMLParser(self.logger)
        self.generator = QAGenerator(self.logger)
        self.exporter = DatasetExporter(config.OUTPUT_DIR, self.logger)
        self._visited_urls: Set[str] = set()

    def _collect_urls(self) -> Dict[str, str]:
        all_urls = {}

        self.logger.info("\n[DÉCOUVERTE] Lecture du sitemap XML...")
        sitemap_urls = self.crawler.get_urls_from_sitemap()
        all_urls.update(sitemap_urls)
        self.logger.info(f"  → {len(sitemap_urls)} URLs depuis le sitemap")

        self.logger.info("[DÉCOUVERTE] Ajout des URLs seed...")
        for category, paths in self.config.SEED_URLS.items():
            for path in paths:
                url = urljoin(self.config.BASE_URL, path)
                if url not in all_urls:
                    all_urls[url] = category

        self.logger.info(f"  → {len(all_urls)} URLs totales à traiter")
        return all_urls

    def _scrape_page(self, url: str, category: str) -> Optional[ScrapedPage]:
        if url in self._visited_urls:
            return None
        self._visited_urls.add(url)

        if not self.robots.can_fetch(url):
            self.logger.warning(f"  Bloqué par robots.txt : {url}")
            return None

        html = self.fetcher.fetch(url)
        if not html:
            return None

        return self.parser.parse(html, url, category)

    def run(self):
        self.logger.info("=" * 70)
        self.logger.info(" DÉMARRAGE PIPELINE v2.1 - TUNISIE TELECOM (FIXED)")
        self.logger.info(" Objectif : ~1000 paires Q/R")
        self.logger.info("=" * 70)

        all_pages: List[ScrapedPage] = []
        all_qa: List[QAEntry] = []

        url_map = self._collect_urls()

        self.logger.info(f"\n[SCRAPING] Traitement de {len(url_map)} URLs...")
        count = 0
        for url, category in url_map.items():
            if count >= self.config.MAX_PAGES:
                self.logger.info(f"  Limite de {self.config.MAX_PAGES} pages atteinte.")
                break

            page = self._scrape_page(url, category)
            if page:
                all_pages.append(page)
                prices_count = len(page.metadata.get("prices", []))
                tables_count = len(page.metadata.get("table_summary", []))
                self.logger.info(
                    f"  ✓ [{category}] {page.title[:50]} "
                    f"(prix:{prices_count}, tableaux:{tables_count})"
                )
                count += 1

                html = self.fetcher.fetch(url)
                if html:
                    internal_links = self.crawler.get_internal_links(html, url)
                    for link in internal_links[:5]:
                        if link not in self._visited_urls and count < self.config.MAX_PAGES:
                            link_category = self.crawler._classify_url(link) or category
                            link_page = self._scrape_page(link, link_category)
                            if link_page:
                                all_pages.append(link_page)
                                self.logger.info(
                                    f"    ↳ [{link_category}] {link_page.title[:45]}")
                                count += 1

        self.logger.info(f"\n[GÉNÉRATION] {len(all_pages)} pages → génération Q/R...")
        for page in all_pages:
            qa_entries = self.generator.generate_from_page(page)
            all_qa.extend(qa_entries)

        self.logger.info(f"\n[EXPORT] {len(all_qa)} paires Q/R...")
        self.exporter.export_json(all_qa)
        self.exporter.export_jsonl(all_qa)
        stats = self.exporter.export_stats(all_qa, len(all_pages))

        self.logger.info("\n" + "=" * 70)
        self.logger.info(" RÉSUMÉ FINAL")
        self.logger.info("=" * 70)
        self.logger.info(f" Pages scrapées         : {len(all_pages)}")
        self.logger.info(f" Paires Q/R générées    : {len(all_qa)}")
        self.logger.info(f" Moyenne Q/R par page   : {stats['avg_qa_per_page']}")
        self.logger.info(f" Catégories couvertes   : {len(stats['by_category'])}")
        self.logger.info(f" Sous-catégories        : {stats['unique_sub_categories']}")
        for cat, cnt in sorted(stats['by_category'].items(), key=lambda x: -x[1]):
            self.logger.info(f"   - {cat:25s} : {cnt} Q/R")
        self.logger.info("=" * 70)

        if len(all_qa) < 1000:
            gap = 1000 - len(all_qa)
            self.logger.info(f"\n  ⚠ Objectif 1000 non atteint. Manque : {gap} paires.")
            self.logger.info(f"  → Conseil : augmentez MAX_PAGES ({self.config.MAX_PAGES})")
        else:
            self.logger.info(f"\n  ✓ Objectif 1000 paires Q/R ATTEINT !")

        return all_qa


# ============================================================================
# 11. CLI
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Pipeline Scraping TT v2.1 — Objectif 1000 Q/R (PFE)"
    )
    parser.add_argument("--max-pages", type=int, default=120,
                        help="Nombre max de pages à scraper (défaut: 120)")
    parser.add_argument("--no-cache", action="store_true",
                        help="Force le re-téléchargement (ignore le cache)")
    args = parser.parse_args()

    config = Config()
    config.MAX_PAGES = args.max_pages

    pipeline = TTScraperPipelineV2(config)
    pipeline.run()


if __name__ == "__main__":
    main()