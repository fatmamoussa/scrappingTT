#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DATA CLEANING SCRIPT - VERSION OPTIMISÉE
Objectif : Garder 1000-1500 paires de qualité pour le fine-tuning
Stratégie : Filtrage intelligent sans être trop agressif
"""

import json
import re
from pathlib import Path
from collections import Counter, defaultdict
from typing import List, Dict, Set
import hashlib

class OptimizedDatasetCleaner:
    def __init__(self, input_file: str, output_dir: str = "./cleaned_dataset_optimized"):
        self.input_file = Path(input_file)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.stats = {
            "original_count": 0,
            "removed_duplicate_answers": 0,
            "removed_low_quality": 0,
            "removed_too_similar_questions": 0,
            "kept_count": 0
        }
        
        # Configuration OPTIMISÉE (moins agressive)
        self.config = {
            # Objectif par catégorie (total ~1200)
            "target_per_category": {
                "entreprise": 350,
                "vas": 300,
                "internet_fixe": 200,
                "internet_mobile": 150,
                "roaming": 120,
                "mobile_prepaid": 80,
                "mobile_postpaid": 50,
                "general": 0  # On garde général à 0
            },
            
            # Seulement les pires sous-catégories
            "blacklist_subcategories": [
                "RSE",  # Pas une offre
                "INSCRIPTION EN LIGNE",  # Page formulaire
                "Offres",  # Page catalogue
                "Offres Prépayées",  # Page catalogue
            ],
            
            # Plus permissif
            "max_questions_per_subcategory": 15,
            "max_generic_answer_examples": 5,  # Augmenté
            "min_answer_length": 60,  # Réduit
            "max_answer_length": 3000,
        }
        
    def load_data(self) -> List[Dict]:
        entries = []
        with open(self.input_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    entries.append(json.loads(line))
        self.stats["original_count"] = len(entries)
        print(f"📂 Chargé : {self.stats['original_count']} entrées")
        return entries
    
    def is_low_quality_answer(self, answer: str) -> bool:
        """Détection de basse qualité - MOINS STRICTE"""
        answer_lower = answer.lower()
        
        # Réponse trop courte
        if len(answer) < self.config["min_answer_length"]:
            return True
        
        # Réponse qui ne contient que des liens et rien d'autre
        if re.match(r'^(https?://\S+\s*)+$', answer_lower):
            return True
        
        # Vérifier si la réponse contient des infos utiles
        useful_indicators = [
            r'\d+',  # Au moins un chiffre (prix, débit, etc.)
            r'\*[0-9#]+\*?#?',  # Code USSD
            r'(Go|Mo|DT|TTC|millimes)',  # Unités
            r'(forfait|option|service|offre)'  # Mots clés
        ]
        
        has_useful_info = any(re.search(pattern, answer) for pattern in useful_indicators)
        
        # Si c'est juste une phrase générique sans info utile
        if not has_useful_info and len(answer.split()) < 30:
            return True
            
        return False
    
    def get_answer_signature(self, answer: str) -> str:
        """Signature de réponse (plus fine)"""
        # Nettoyer les nombres spécifiques qui peuvent varier
        cleaned = re.sub(r'\d+\.?\d*', 'X', answer)  # Remplacer les chiffres par X
        cleaned = re.sub(r'\s+', ' ', cleaned)[:300]
        return hashlib.md5(cleaned.encode()).hexdigest()
    
    def get_question_type(self, question: str) -> str:
        """Catégorise le type de question pour mieux gérer la déduplication"""
        q_lower = question.lower()
        if any(w in q_lower for w in ["coûte", "tarif", "prix", "abonnement"]):
            return "price"
        if any(w in q_lower for w in ["souscrire", "abonner", "activer"]):
            return "subscription"
        if any(w in q_lower for w in ["résilier", "désactiver", "annuler"]):
            return "cancellation"
        if any(w in q_lower for w in ["qu'est-ce", "c'est quoi", "décrire"]):
            return "definition"
        if any(w in q_lower for w in ["avantage", "pourquoi choisir"]):
            return "advantage"
        if "*" in question or "#" in question:
            return "ussd"
        return "general"
    
    def clean_dataset(self, entries: List[Dict]) -> List[Dict]:
        print("\n🧹 Début du nettoyage optimisé...")
        
        # Étape 1: Filtrage basique
        filtered = []
        category_count = defaultdict(int)
        
        for entry in entries:
            cat = entry["metadata"]["category"]
            subcat = entry["metadata"]["sub_category"]
            
            # Skip general
            if cat == "general":
                continue
            
            # Skip blacklist
            if subcat in self.config["blacklist_subcategories"]:
                continue
            
            # Vérifier qualité
            answer = entry["messages"][1]["content"]
            if self.is_low_quality_answer(answer):
                self.stats["removed_low_quality"] += 1
                continue
            
            # Vérifier limite par catégorie (soft limit, on garde malgré tout)
            if category_count[cat] < self.config["target_per_category"].get(cat, 100):
                filtered.append(entry)
                category_count[cat] += 1
            else:
                # On garde quand même les Q/R de très haute qualité si on dépasse
                question = entry["messages"][0]["content"]
                if "prix" in question.lower() or "*" in answer:
                    filtered.append(entry)
                    category_count[cat] += 1
        
        print(f"  ✓ Filtrage basique : {len(filtered)} entrées")
        
        # Étape 2: Déduplication intelligente par (sous-catégorie + type de question)
        grouped = defaultdict(list)
        for entry in filtered:
            key = (entry["metadata"]["sub_category"], self.get_question_type(entry["messages"][0]["content"]))
            grouped[key].append(entry)
        
        deduped = []
        answer_signatures_per_group = defaultdict(set)
        
        for key, items in grouped.items():
            # Trier : les questions de prix et USSD en priorité
            items.sort(key=lambda x: (
                0 if "price" in str(key) or "ussd" in str(key) else 1,
                -len(x["messages"][1]["content"])  # Plus long = plus d'info
            ))
            
            kept_for_group = []
            for item in items:
                answer = item["messages"][1]["content"]
                sig = self.get_answer_signature(answer)
                
                if sig not in answer_signatures_per_group[key]:
                    answer_signatures_per_group[key].add(sig)
                    kept_for_group.append(item)
                else:
                    # Si même réponse mais question différente, on garde quand même max 2
                    count_same_answer = sum(1 for k in answer_signatures_per_group[key] if k == sig)
                    if count_same_answer < 2:
                        kept_for_group.append(item)
                    else:
                        self.stats["removed_duplicate_answers"] += 1
            
            # Limite par sous-catégorie (plus permissif)
            deduped.extend(kept_for_group[:self.config["max_questions_per_subcategory"]])
        
        print(f"  ✓ Déduplication : {len(deduped)} entrées")
        
        # Étape 3: Suppression des questions trop similaires (seuil plus élevé)
        final = []
        question_hashes_per_subcat = defaultdict(set)
        
        for entry in deduped:
            subcat = entry["metadata"]["sub_category"]
            question = entry["messages"][0]["content"]
            
            # Normaliser la question pour comparaison
            q_normalized = re.sub(r'[^\w\s]', '', question.lower())
            q_normalized = re.sub(r'\s+', ' ', q_normalized).strip()
            q_hash = hashlib.md5(q_normalized.encode()).hexdigest()
            
            if q_hash not in question_hashes_per_subcat[subcat]:
                question_hashes_per_subcat[subcat].add(q_hash)
                final.append(entry)
            else:
                self.stats["removed_too_similar_questions"] += 1
        
        self.stats["kept_count"] = len(final)
        print(f"  ✓ Final : {len(final)} entrées")
        
        return final
    
    def export_and_analyze(self, entries: List[Dict]):
        """Export avec analyse détaillée"""
        
        # Export JSONL
        output_jsonl = self.output_dir / "dataset_ready_for_finetune.jsonl"
        with open(output_jsonl, 'w', encoding='utf-8') as f:
            for entry in entries:
                f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        
        # Analyse détaillée
        category_dist = Counter()
        question_type_dist = Counter()
        examples_by_category = defaultdict(list)
        
        for entry in entries:
            cat = entry["metadata"]["category"]
            q_type = self.get_question_type(entry["messages"][0]["content"])
            category_dist[cat] += 1
            question_type_dist[q_type] += 1
            if len(examples_by_category[cat]) < 3:
                examples_by_category[cat].append({
                    "question": entry["messages"][0]["content"],
                    "answer_preview": entry["messages"][1]["content"][:100]
                })
        
        # Rapport
        report = {
            "summary": {
                "total_kept": len(entries),
                "original_count": self.stats["original_count"],
                "kept_percentage": round(100 * len(entries) / self.stats["original_count"], 1)
            },
            "category_distribution": dict(category_dist),
            "question_type_distribution": dict(question_type_dist),
            "examples_by_category": dict(examples_by_category),
            "cleaning_stats": self.stats
        }
        
        # Export rapport JSON
        output_json = self.output_dir / "dataset_report.json"
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        return report
    
    def print_report(self, report: dict):
        print("\n" + "="*60)
        print(" RAPPORT FINAL - DATASET READY FOR FINE-TUNING")
        print("="*60)
        print(f" ✅ Paires conservées     : {report['summary']['total_kept']}")
        print(f" 📊 Taux de conservation : {report['summary']['kept_percentage']}%")
        print(f" 📉 Supprimées           : {self.stats['original_count'] - report['summary']['total_kept']}")
        print("-"*60)
        print("\n📂 Distribution par catégorie :")
        for cat, count in sorted(report['category_distribution'].items(), key=lambda x: -x[1]):
            bar = "█" * int(count / 10)
            print(f"   {cat:20s} : {count:3d} Q/R  {bar}")
        
        print("\n❓ Types de questions :")
        for qtype, count in sorted(report['question_type_distribution'].items(), key=lambda x: -x[1]):
            print(f"   • {qtype:15s} : {count:3d}")
        
        print("\n" + "="*60)
        
        # Recommandations pour le split train/val/test
        total = report['summary']['total_kept']
        train = int(total * 0.7)
        val = int(total * 0.15)
        test = total - train - val
        
        print("\n🎯 SPLIT RECOMMANDÉ POUR FINE-TUNING :")
        print(f"   📚 Train  (70%) : {train} paires")
        print(f"   🔍 Val    (15%) : {val} paires")
        print(f"   🧪 Test   (15%) : {test} paires")
        
        print("\n💡 PROCHAINES ÉTAPES :")
        print("   1. Visualisez quelques exemples aléatoires :")
        print("      python -c \"import json; data=[json.loads(l) for l in open('cleaned_dataset_optimized/dataset_ready_for_finetune.jsonl')]; import random; print(random.choice(data)['messages'][0]['content'])\"")
        print("\n   2. Lancez le fine-tuning avec ce dataset !")
        print(f"   3. Objectif atteint : ~{total} paires de qualité")


def split_dataset(input_file: str, output_dir: str = "./cleaned_dataset_optimized"):
    """Fonction utilitaire pour split train/val/test"""
    import random
    from pathlib import Path
    
    # Charger toutes les entrées
    entries = []
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                entries.append(json.loads(line))
    
    # Shuffle
    random.seed(42)
    random.shuffle(entries)
    
    # Split
    total = len(entries)
    train_end = int(total * 0.7)
    val_end = int(total * 0.85)
    
    train = entries[:train_end]
    val = entries[train_end:val_end]
    test = entries[val_end:]
    
    # Sauvegarde
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    splits = {"train": train, "val": val, "test": test}
    
    for name, data in splits.items():
        with open(output_path / f"{name}.jsonl", 'w', encoding='utf-8') as f:
            for entry in data:
                f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    
    print(f"\n✅ Dataset splitté dans {output_dir}/")
    print(f"   train.jsonl : {len(train)} paires")
    print(f"   val.jsonl   : {len(val)} paires")
    print(f"   test.jsonl  : {len(test)} paires")
    
    return train, val, test


def main():
    # Configuration
    input_file = "./output/dataset_v2.jsonl"
    output_dir = "./cleaned_dataset_optimized"
    
    # Nettoyage optimisé
    cleaner = OptimizedDatasetCleaner(input_file, output_dir)
    entries = cleaner.load_data()
    cleaned = cleaner.clean_dataset(entries)
    report = cleaner.export_and_analyze(cleaned)
    cleaner.print_report(report)
    
    # Split automatique
    print("\n" + "="*60)
    print(" 📁 CRÉATION DES FICHIERS SPLITTÉS")
    print("="*60)
    split_dataset(
        f"{output_dir}/dataset_ready_for_finetune.jsonl",
        output_dir
    )


if __name__ == "__main__":
    main()