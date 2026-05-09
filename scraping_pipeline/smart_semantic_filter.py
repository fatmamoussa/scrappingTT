#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SMART SEMANTIC FILTER - Version Intelligente (Objectif 1000+ paires)
Garder les réponses utiles, supprimer uniquement les vides
"""

import json
import re
from pathlib import Path
from collections import Counter

def is_truly_empty_answer(answer: str) -> bool:
    """Détecte les réponses VRAIMENT vides (sans aucune information utile)"""
    
    # Réponse trop courte
    if len(answer) < 35:
        return True
    
    # Vérifie si la réponse contient des informations utiles
    has_useful_info = any([
        r'\d+\.?\d*\s*(?:DT|TTC|millimes|dinar)' in answer,  # Prix
        r'\*[0-9#]+\*?#?' in answer,  # Code USSD
        r'\d+\s*(?:Go|Mo|GB|MB)' in answer,  # Volume données
        r'\d+\s*(?:heures|minutes|jours|mois|h|min|j)' in answer,  # Durée
        r'\d{2,}' in answer,  # Nombres (souvent utiles)
        r'valable\s+\d+' in answer.lower(),  # Validité
        r'[0-9]{8,}' in answer,  # Numéro de téléphone
    ])
    
    if not has_useful_info:
        # Si c'est juste une phrase générique sans info
        generic_phrases = [
            "consultez le site web", "appelez le 1298", "contactez le service client",
            "rendez-vous dans l'espace tt", "pour plus d'informations"
        ]
        if any(phrase in answer.lower() for phrase in generic_phrases):
            # Vérifier si c'est la SEULE chose dans la réponse
            words = answer.split()
            if len(words) < 20:  # Courte et générique
                return True
    
    return False

def has_ussd_code(answer: str) -> bool:
    """Vérifie la présence d'un code USSD"""
    return bool(re.search(r'\*[0-9#]+\*?#?', answer))

def has_price(answer: str) -> bool:
    """Vérifie la présence d'un prix"""
    return bool(re.search(r'\d+\.?\d*\s*(?:DT|TTC|millimes)', answer, re.IGNORECASE))

def is_high_quality_pair(entry: dict) -> tuple[bool, str, float]:
    """
    Évalue la qualité d'une paire Q/R.
    Retourne (garder, raison, score)
    """
    question = entry['messages'][0]['content']
    answer = entry['messages'][1]['content']
    entity = entry['metadata']['sub_category']
    
    # PÉNALITÉS (ce qu'on supprime vraiment)
    
    # 1. Réponse vraiment vide
    if is_truly_empty_answer(answer):
        return False, "réponse_vide", 0
    
    # 2. Trop longue (page entière)
    if len(answer) > 3500:
        return False, "trop_longue", 0
    
    # 3. Incohérence grave Question/Réponse
    if len(entity) > 4 and entity not in answer:
        entity_variants = [entity.lower(), entity.upper(), entity.capitalize(), entity.replace(' ', '')]
        if not any(var in answer for var in entity_variants):
            return False, "incohérence_majeure", 0
    
    # BONUS (ce qu'on veut garder)
    score = 0.5  # Score de base
    
    if has_ussd_code(answer):
        score += 0.5  # +0.5 pour USSD (très utile)
    if has_price(answer):
        score += 0.4  # +0.4 pour prix
    if re.search(r'\d+\s*(?:Go|Mo)', answer, re.IGNORECASE):
        score += 0.3  # +0.3 pour volume data
    if len(answer) > 150:
        score += 0.2  # +0.2 pour réponse détaillée
    
    # Les réponses de souscription/résiliation avec infos sont gardées
    if any(kw in question.lower() for kw in ['souscrire', 'abonner', 'activer', 'résilier', 'désactiver']):
        if has_useful_info := (has_ussd_code(answer) or has_price(answer) or len(answer) > 150):
            score += 0.3
    
    return True, "bonne_qualité", min(score, 1.0)

def smart_filter(input_file: Path, output_file: Path, min_score: float = 0.4):
    """Filtre intelligent avec seuil de score ajustable"""
    
    kept = 0
    stats = Counter()
    score_distribution = Counter()
    
    with open(input_file, 'r', encoding='utf-8') as infile, \
         open(output_file, 'w', encoding='utf-8') as outfile:
        
        for line in infile:
            entry = json.loads(line)
            keep, reason, score = is_high_quality_pair(entry)
            stats[reason] += 1
            score_distribution[int(score * 10)] += 1
            
            if keep and score >= min_score:
                outfile.write(json.dumps(entry, ensure_ascii=False) + '\n')
                kept += 1
    
    print(f"\n📊 Résultats du filtrage intelligent :")
    print(f"   ✅ Paires gardées : {kept}")
    print(f"\n   📉 Suppressions :")
    for reason, count in stats.most_common():
        if reason != 'bonne_qualité':
            print(f"      - {reason}: {count}")
    print(f"      - bonne_qualité: {stats['bonne_qualité']}")
    
    print(f"\n   📊 Distribution des scores (sur 10) :")
    for score in sorted(score_distribution.keys()):
        print(f"      - Score {score/10:.1f}: {score_distribution[score]} paires")
    
    return kept

def analyze_dataset(input_file: Path):
    """Analyse rapide du dataset"""
    entries = []
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            entries.append(json.loads(line))
    
    print(f"\n📈 ANALYSE DU DATASET :")
    print(f"   Total : {len(entries)} paires")
    
    # Distribution par catégorie
    cat_dist = Counter()
    for e in entries:
        cat_dist[e['metadata']['category']] += 1
    
    print(f"\n   Catégories :")
    for cat, count in cat_dist.most_common():
        print(f"      - {cat}: {count}")
    
    # Types de questions
    q_types = Counter()
    for e in entries:
        q = e['messages'][0]['content'].lower()
        if 'prix' in q or 'coûte' in q or 'tarif' in q:
            q_types['prix'] += 1
        elif 'ussd' in q or '*' in q:
            q_types['ussd'] += 1
        elif 'souscrire' in q or 'abonner' in q or 'activer' in q:
            q_types['souscription'] += 1
        elif 'résilier' in q or 'désactiver' in q or 'annuler' in q:
            q_types['résiliation'] += 1
        elif 'validité' in q or 'dure' in q:
            q_types['validité'] += 1
        else:
            q_types['général'] += 1
    
    print(f"\n   Types de questions :")
    for qtype, count in q_types.most_common():
        print(f"      - {qtype}: {count}")

if __name__ == "__main__":
    # Chercher le fichier d'entrée
    input_candidates = [
        Path("cleaned_dataset_optimized/dataset_ready_for_finetune_SEMANTIC.jsonl"),
        Path("cleaned_dataset_optimized/dataset_ready_for_finetune_FINAL.jsonl"),
        Path("output/dataset_v2.jsonl"),
    ]
    
    input_file = None
    for candidate in input_candidates:
        if candidate.exists():
            input_file = candidate
            break
    
    if not input_file:
        print("❌ Aucun fichier d'entrée trouvé !")
        exit(1)
    
    output_file = Path("cleaned_dataset_optimized/dataset_FINAL_1000.jsonl")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"🔍 Filtrage intelligent de {input_file.name}...")
    kept = smart_filter(input_file, output_file, min_score=0.3)  # Seuil plus bas pour garder plus
    
    print(f"\n🎯 Objectif 1000 paires : {kept}/1000 ({kept/10:.1f}%)")
    
    if kept >= 1000:
        print("\n🎉 OBJECTIF ATTEINT ! Vous pouvez lancer le fine-tuning.")
        analyze_dataset(output_file)
    else:
        print(f"\n⚠️  Manque {1000 - kept} paires. Suggestions :")
        print("   1. Lancez le scraping avec: python run_me.py --max-pages 200")
        print("   2. OU réduisez le seuil de score (min_score=0.2)")

        # Option: recharger avec seuil plus bas
        if kept < 900:
            print("\n   → Tentative avec seuil plus bas (0.2)...")
            output_file2 = Path("cleaned_dataset_optimized/dataset_FINAL_1000_v2.jsonl")
            kept2 = smart_filter(input_file, output_file2, min_score=0.2)
            if kept2 >= 1000:
                print(f"\n🎉 Avec seuil 0.2 : {kept2} paires !")
                analyze_dataset(output_file2)