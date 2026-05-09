# scripts/final_jsonl_cleaner.py
import json
import re
from pathlib import Path

def clean_jsonl_file(input_path: Path, output_path: Path):
    """Nettoie et valide un fichier jsonl ligne par ligne."""
    cleaned_count = 0
    error_count = 0

    with open(input_path, 'r', encoding='utf-8') as infile, \
         open(output_path, 'w', encoding='utf-8') as outfile:

        for line_num, line in enumerate(infile, 1):
            line = line.strip()
            if not line:
                continue

            try:
                entry = json.loads(line)

                # 1. Nettoyer les messages (trim)
                for msg in entry['messages']:
                    msg['content'] = msg['content'].strip()

                # 2. Valider la structure des messages
                if len(entry['messages']) != 2 or entry['messages'][0]['role'] != 'user' or entry['messages'][1]['role'] != 'assistant':
                    print(f"  ERREUR ligne {line_num} : Structure des messages invalide")
                    error_count += 1
                    continue

                # 3. Vérifier que les réponses ne sont pas des pages entières (trop longues)
                #    (garder trace pour analyse, sans supprimer brutalement)
                if len(entry['messages'][1]['content']) > 4000:
                    print(f"  ATTENTION ligne {line_num} : Réponse très longue ({len(entry['messages'][1]['content'])} chars). À vérifier manuellement.")
                    # On garde, mais on le note.

                # Ré-encoder proprement
                new_line = json.dumps(entry, ensure_ascii=False)
                outfile.write(new_line + '\n')
                cleaned_count += 1

            except json.JSONDecodeError as e:
                print(f"  ERREUR ligne {line_num} : {e}")
                error_count += 1
                # Tenter de réparer les guillemets mal échappés (cas avancé)
                # Ceci est un correctif basique, pas une solution miracle.
                try:
                    # Remplacer les " non échappés dans les chaînes (très risqué)
                    # Une meilleure solution est de corriger le générateur en amont.
                    pass
                except:
                    pass

    return cleaned_count, error_count

if __name__ == "__main__":
    input_file = Path("cleaned_dataset_optimized/dataset_ready_for_finetune.jsonl")
    output_file = Path("cleaned_dataset_optimized/dataset_ready_for_finetune_FINAL.jsonl")

    print(f"Nettoyage final de {input_file}...")
    cleaned, errors = clean_jsonl_file(input_file, output_file)

    print(f"✅ Nettoyage terminé : {cleaned} lignes valides, {errors} erreurs.")
    print(f"📁 Fichier final : {output_file}")

    if errors == 0:
        print("🎉 Fichier prêt pour le fine-tuning !")