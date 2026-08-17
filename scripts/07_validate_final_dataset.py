import json
from pathlib import Path

def validate_dataset(final_dir: str = "data/final"):
    final_path = Path(final_dir)
    if not final_path.exists():
        print(f"Error: Directory {final_dir} does not exist.")
        return

    json_files = list(final_path.glob("*.json"))
    print(f"Validating {len(json_files)} JSON files in {final_dir}...")

    valid_count = 0
    invalid_count = 0

    total_nodes = 0
    total_articles = 0
    total_tables = 0
    total_forms = 0

    for json_file in json_files:
        if json_file.name == "entity_graph.json":
            continue  # Skip graph json file

        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Check required root keys
            if isinstance(data, dict) and "doc_id" in data and "nodes" in data:
                valid_count += 1
                nodes = data.get("nodes", [])
                total_nodes += len(nodes)

                for node in nodes:
                    n_type = node.get("type", "article")
                    if n_type == "article":
                        total_articles += 1
                    elif n_type == "form_template":
                        total_forms += 1

                    if node.get("tables"):
                        total_tables += len(node["tables"])
            elif isinstance(data, list):
                # Standard legacy data/final format (list of articles)
                valid_count += 1
                total_nodes += len(data)
                total_articles += len(data)
            else:
                invalid_count += 1
                print(f"[INVALID] {json_file.name}: Missing required root keys.")

        except Exception as e:
            invalid_count += 1
            print(f"[ERROR] {json_file.name}: Failed to parse JSON ({e})")

    print("\n" + "="*50)
    print("DATASET VALIDATION SUMMARY")
    print("="*50)
    print(f"Total JSON Files Validated: {valid_count}")
    print(f"Invalid JSON Files:        {invalid_count}")
    print(f"Total Structural Nodes:   {total_nodes}")
    print(f"Total Legal Articles:     {total_articles}")
    print(f"Total Tables Extracted:   {total_tables}")
    print(f"Total Forms/Contracts:    {total_forms}")
    print("="*50)

if __name__ == "__main__":
    validate_dataset()
