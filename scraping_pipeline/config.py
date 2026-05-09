#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONFIGURATION - VERSION AUGMENTÉE (Objectif 1000+ paires)
"""

from pathlib import Path

class Config:
    BASE_URL = "https://www.tunisietelecom.tn"
    ESHOP_URL = "https://eshop.tunisietelecom.tn"
    SITEMAP_URLS = [
        "https://www.tunisietelecom.tn/sitemap.xml",
        "https://www.tunisietelecom.tn/sitemap_index.xml",
    ]

    USER_AGENT = "TT-ChatbotResearch/2.1 (PFE Academic Project; contact@example.tn)"
    REQUEST_DELAY = 1.5  # Réduit pour plus de pages
    REQUEST_TIMEOUT = 15
    MAX_RETRIES = 3
    RETRY_BACKOFF = 2
    MAX_PAGES = 200  # AUGMENTÉ : 120 → 200

    CACHE_DIR = Path("./cache_html")
    OUTPUT_DIR = Path("./output")
    LOG_FILE = Path("./scraping_v2.log")

    # MOTS-CLÉS ÉTENDUS
    RELEVANT_KEYWORDS = [
        "particulier", "mobile", "internet", "fixe", "offre", "forfait",
        "prepay", "postpay", "roaming", "international", "entreprise",
        "business", "assistance", "paiement", "recharge", "divertissement",
        "waffi", "rapido", "box5g", "netbox", "mobiref", "trankil",
        "ohmega", "telecomoney", "ttcash", "mytt", "portabilite",
        "mouzikti", "smartroaming", "passroaming", "corporate", "smsplus",
        "4g", "5g", "fibre", "adsl", "vdsl", "passetudiant", "hadranet",
        "jaweknet", "fancy", "duo", "kallemni", "privilege", "select",
        "optimum", "dimconnect", "passmarhaba", "esim", "sajalni",
        "facture", "agence", "contact", "faq", "aide", "support",
    ]

    # URLs SEED AUGMENTÉES
    SEED_URLS = {
        "mobile_prepaid": [
            "/particulier/mobile/offres-prepayees/trankil/",
            "/particulier/mobile/offres-prepayees/passetudiant/",
            "/particulier/mobile/offres-prepayees/hadranet/",
            "/particulier/mobile/offres-prepayees/bigbonustt/",
            "/particulier/mobile/offres-prepayees/jaweknet/",
            "/particulier/mobile/offres-prepayees/passmarhaba/",
            "/particulier/mobile/offres-prepayees/",
        ],
        "mobile_postpaid": [
            "/particulier/mobile/offres-a-facture/forfaitsohmega/",
            "/particulier/mobile/offres-a-facture/forfaitsohlavoix/",
            "/particulier/mobile/offres-a-facture/fancy/",
            "/particulier/mobile/offres-a-facture/",
        ],
        "internet_mobile": [
            "/particulier/mobile/internet-mobile/forfaitspartages/",
            "/particulier/mobile/internet-mobile/forfaits/",
            "/particulier/mobile/internet-mobile/ehdianet/",
            "/particulier/mobile/internet-mobile/prolongation/",
            "/particulier/mobile/internet-mobile/transfertinternet/",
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
            "/particulier/mobile/international-roaming/optionstt/",
            "/particulier/mobile/international-roaming/",
        ],
        "entreprise": [
            "/entreprise/business-solutions/",
            "/entreprise/business-solutions/mobile/corporate/privilege/",
            "/entreprise/business-solutions/mobile/corporate/selecteplus/",
            "/entreprise/business-solutions/mobile/corporate/optimumplus/",
            "/entreprise/business-solutions/mobile/corporate/dimconnect/",
            "/entreprise/business-solutions/mobile/services/smsplus/",
            "/entreprise/business-solutions/fixe/services/numeroplatine/",
            "/entreprise/business-solutions/fixe/corporate/forfaitpartage/",
            "/entreprise/",
        ],
        "vas": [
            "/particulier/divertissement/musique-vod/mouzikti/",
            "/particulier/mobile/options-services/mytt/",
            "/particulier/mobile/options-services/portabilite/",
            "/particulier/mobile/options-services/codes-des-services/",
            "/particulier/mobile/options-services/esim/",
            "/particulier/mobile/options-services/sajalni/",
            "/particulier/mobile/options-services/sosbip/",
            "/particulier/mobile/options-services/sossolde/",
            "/particulier/mobile/options-services/duo/",
            "/particulier/mobile/options-services/kallemni/",
            "/particulier/mobile/options-services/tabba3ni/",
            "/particulier/mobile/options-services/transfertdappel/",
            "/particulier/mobile/options-services/messagerievocale/",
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