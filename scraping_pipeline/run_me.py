#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RUN_ME.PY - Pipeline complet pour atteindre 1000 paires Q/R
Exécute : Scraping → Nettoyage → Filtrage intelligent → Split
"""

import subprocess
import sys
import os
from pathlib import Path

def print_header(text: str):
    print("\n" + "=" * 70)
    print(f" {text}")
    print("=" * 70)

def run_command(cmd: str, description: str) -> bool:
    """Exécute une commande et retourne True si succès"""
    print_header(description)
    print(f"📝 Commande: {cmd}")
    
    result = subprocess.run(cmd, shell=True, capture_output=False)
    
    if result.returncode == 0:
        print(f"✅ {description} terminé avec succès")
        return True
    else:
        print(f"❌ Erreur dans {description} (code {result.returncode})")
        return False

def main():
    print_header("PIPELINE COMPLET - TUNISIE TELECOM")
    print("🎯 Objectif : 1000+ paires Q/R pour fine-tuning")
    
    # Créer les dossiers nécessaires
    Path("./output").mkdir(exist_ok=True)
    Path("./cleaned_dataset_optimized").mkdir(exist_ok=True)
    Path("./cache_html").mkdir(exist_ok=True)
    
    # Étape 1: Scraping (si demandé)
    print_header("ÉTAPE 1 : SCRAPING")
    response = input("Lancer le scraping ? (o/n) [par défaut: o]: ").strip().lower()
    
    if response != 'n':
        max_pages = input("Nombre max de pages [200]: ").strip()
        max_pages = max_pages if max_pages else "200"
        
        cmd = f"python scraping_pipeline.py --max-pages {max_pages}"
        if input("Ignorer le cache ? (o/n) [n]: ").strip().lower() == 'o':
            cmd += " --no-cache"
        
        if not run_command(cmd, "SCRAPING"):
            print("⚠️ Le scraping a rencontré des erreurs, mais on continue...")
    
    # Étape 2: Nettoyage JSON (validation)
    print_header("ÉTAPE 2 : VALIDATION JSON")
    
    # Créer le script de validation JSON temporaire
    json_cleaner = '''
import json
from pathlib import Path

input_file = Path("output/dataset_v2.jsonl")
if not input_file.exists():
    print("❌ Fichier non trouvé, scraping peut-être pas exécuté")
    exit(1)

output_file = Path("cleaned_dataset_optimized/dataset_validated.jsonl")
output_file.parent.mkdir(exist_ok=True)

cleaned = 0
errors = 0

with open(input_file, 'r', encoding='utf-8') as infile, \\
     open(output_file, 'w', encoding='utf-8') as outfile:
    
    for line_num, line in enumerate(infile, 1):
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
            for msg in entry['messages']:
                msg['content'] = msg['content'].strip()
            outfile.write(json.dumps(entry, ensure_ascii=False) + '\\n')
            cleaned += 1
        except json.JSONDecodeError as e:
            errors += 1
            print(f"Erreur ligne {line_num}: {e}")

print(f"✅ Validé: {cleaned} paires, {errors} erreurs")
'''
    
    with open("temp_json_cleaner.py", "w", encoding='utf-8') as f:
        f.write(json_cleaner)
    
    run_command("python temp_json_cleaner.py", "VALIDATION JSON")
    
    # Étape 3: Filtrage intelligent
    print_header("ÉTAPE 3 : FILTRAGE INTELLIGENT")
    
    if not run_command("python smart_semantic_filter.py", "FILTRAGE SÉMANTIQUE"):
        print("❌ Le filtrage a échoué")
        return
    
    # Étape 4: Split train/val/test
    print_header("ÉTAPE 4 : SPLIT TRAIN/VAL/TEST")
    
    split_script = '''
import json
import random
from pathlib import Path

input_file = Path("cleaned_dataset_optimized/dataset_FINAL_1000.jsonl")
if not input_file.exists():
    input_file = Path("cleaned_dataset_optimized/dataset_FINAL_1000_v2.jsonl")
if not input_file.exists():
    print("❌ Aucun fichier final trouvé")
    exit(1)

entries = []
with open(input_file, 'r', encoding='utf-8') as f:
    for line in f:
        if line.strip():
            entries.append(json.loads(line))

print(f"📂 Chargé {len(entries)} paires")

random.seed(42)
random.shuffle(entries)

total = len(entries)
train_end = int(total * 0.7)
val_end = int(total * 0.85)

splits = {
    'train': entries[:train_end],
    'val': entries[train_end:val_end],
    'test': entries[val_end:]
}

for name, data in splits.items():
    output_file = Path(f"cleaned_dataset_optimized/{name}_FINAL.jsonl")
    with open(output_file, 'w', encoding='utf-8') as f:
        for entry in data:
            f.write(json.dumps(entry, ensure_ascii=False) + '\\n')
    print(f"✅ {name}: {len(data)} paires -> {output_file}")

print(f"\\n📊 Distribution finale:")
print(f"   Train: {len(splits['train'])}")
print(f"   Val:   {len(splits['val'])}")
print(f"   Test:  {len(splits['test'])}")
'''
    
    with open("temp_split.py", "w", encoding='utf-8') as f:
        f.write(split_script)
    
    run_command("python temp_split.py", "SPLIT DU DATASET")
    
    # Étape 5: Nettoyage des fichiers temporaires
    print_header("ÉTAPE 5 : NETTOYAGE")
    for temp_file in ["temp_json_cleaner.py", "temp_split.py"]:
        if Path(temp_file).exists():
            Path(temp_file).unlink()
            print(f"🗑️ Supprimé: {temp_file}")
    
    # Étape 6: Résumé final
    print_header("RÉSUMÉ FINAL")
    
    # Compter les paires finales
    final_files = list(Path("cleaned_dataset_optimized").glob("*_FINAL.jsonl"))
    
    if final_files:
        total_pairs = 0
        for f in final_files:
            with open(f, 'r', encoding='utf-8') as fp:
                count = sum(1 for _ in fp)
                total_pairs += count
                print(f"   📄 {f.name}: {count} paires")
        print(f"\n   ✅ TOTAL GLOBAL: {total_pairs} paires")
        
        if total_pairs >= 1000:
            print("\n🎉🎉🎉 OBJECTIF 1000+ PAIRES ATTEINT ! 🎉🎉🎉")
            print("\n🚀 Vous pouvez maintenant lancer le fine-tuning avec:")
            print("   - train_FINAL.jsonl")
            print("   - val_FINAL.jsonl")
            print("   - test_FINAL.jsonl")
        else:
            print(f"\n⚠️ Objectif: {total_pairs}/1000 ({total_pairs/10:.1f}%)")
            print("\n💡 Suggestions pour atteindre 1000:")
            print("   1. Lancez à nouveau le scraping avec --max-pages 250")
            print("   2. Vérifiez que toutes les URLs seed sont accessibles")
    else:
        print("❌ Aucun fichier final trouvé")
    
    print("\n" + "=" * 70)

if __name__ == "__main__":
    main()