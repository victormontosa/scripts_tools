import csv
import os

def normalize_name(name):
    """Normalize journal name for comparison: lowercase, strip whitespace."""
    if not name:
        return ""
    return name.lower().strip()

def load_journals_simple(filepath, delimiter, encoding='utf-8'):
    """Load journal names from the first column of a CSV (for simple list)."""
    journals = set()
    original_names = {}
    
    try:
        with open(filepath, mode='r', encoding=encoding, errors='replace') as f:
            reader = csv.reader(f, delimiter=delimiter)
            header = next(reader, None) # Skip header
            
            for row in reader:
                if row:
                    original_name = row[0]
                    norm_name = normalize_name(original_name)
                    if norm_name:
                        journals.add(norm_name)
                        original_names[norm_name] = original_name
    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return set(), {}

    return journals, original_names

def load_journals_with_data(filepath, delimiter, encoding='utf-8'):
    """Load journal data from CSV using DictReader."""
    journals_data = {} # norm_name -> row dict
    
    try:
        with open(filepath, mode='r', encoding=encoding, errors='replace') as f:
            # Handle BOM if present by using utf-8-sig if needed, but 'replace' handles some
            # DictReader uses the first row as field names
            reader = csv.DictReader(f, delimiter=delimiter)
            
            for row in reader:
                # Assuming first key/column is the name, but allow access by field name
                # We need to find which key corresponds to the name.
                # Based on previous output: "Journal name"
                
                # Check for likely name key
                name_key = "Journal name"
                if name_key not in row:
                    # Fallback or check keys
                    keys = list(row.keys())
                    if keys:
                        name_key = keys[0]
                
                original_name = row.get(name_key, "")
                norm_name = normalize_name(original_name)
                
                if norm_name:
                    journals_data[norm_name] = row

    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return {}

    return journals_data

def main():
    convenio_path = 'UPV_convenio.csv'
    oncology_path = 'Oncology.csv'

    if not os.path.exists(convenio_path) or not os.path.exists(oncology_path):
        print("Error: Could not find one of the input files.")
        return

    # Load Convenio (simple list)
    convenio_set, convenio_originals = load_journals_simple(convenio_path, delimiter=',', encoding='latin-1')
    
    # Load Oncology (with data)
    oncology_data = load_journals_with_data(oncology_path, delimiter=';', encoding='utf-8')
    oncology_set = set(oncology_data.keys())

    # Find intersection
    common_journals = convenio_set.intersection(oncology_set)

    print(f"Total revistas en Convenio: {len(convenio_set)}")
    print(f"Total revistas en Oncology: {len(oncology_set)}")
    print(f"Revistas encontradas en ambos (Coincidencias): {len(common_journals)}")
    print("-" * 40)
    print("LISTADO COMPLETO DE COINCIDENCIAS:")
    if common_journals:
        for norm_name in sorted(common_journals):
            print(f" - {convenio_originals[norm_name]}") 
    else:
        print("No se encontraron coincidencias exactas.")

    print("\n" + "=" * 40)
    print("LISTADO Q1 (Con JIF 2024):")
    print("=" * 40)
    
    q1_matches = []
    
    for norm_name in common_journals:
        data = oncology_data.get(norm_name, {})
        # Check specific columns. Previous output showed headers:
        # Journal name;JCR Abbreviation;Publisher;ISSN;eISSN;Category;Edition;Total Citations;2024 JIF;JIF Quartile;2024 JCI;% of Citable OA
        quartile = data.get("JIF Quartile", "").strip()
        jci = data.get("2024 JIF", "N/A")
        
        if quartile == "Q1":
            q1_matches.append((convenio_originals[norm_name], jci))
            
    if q1_matches:
        # Sort by name
        q1_matches.sort(key=lambda x: x[0])
        print(f"{'Revista':<60} | {'2024 JIF'}")
        print("-" * 75)
        for name, jci in q1_matches:
            print(f"{name:<60} | {jci}")
        print(f"\nTotal revistas Q1 coincidentes: {len(q1_matches)}")
    else:
        print("No se encontraron revistas Q1 en las coincidencias.")

if __name__ == "__main__":
    main()
