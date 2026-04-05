import sqlite3
import argparse
import sys
import json
import os
from code_arch_analyzer.model.analyzer_service import AnalyzerService

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.path.join(
    BASE_DIR, 
    "tests", 
    "test_data", 
    "technical_debt_dataset", 
    "td_V2.db"
)

def get_random_projects(db_cursor, limit):
    db_cursor.execute("""
        SELECT PROJECT_ID, PROJECT_KEY, GIT_LINK 
        FROM PROJECTS 
        WHERE GIT_LINK IS NOT NULL AND GIT_LINK != ''
        ORDER BY RANDOM() 
        LIMIT ?
    """, (limit,))
    return db_cursor.fetchall()

def get_db_expectations(db_cursor, project_id):
    db_cursor.execute("""
        SELECT 
            COMPLEXITY, 
            COGNITIVE_COMPLEXITY, 
            CODE_SMELLS, 
            BUGS, 
            VULNERABILITIES,
            ARCH_VIOLATIONS,
            SQALE_RATING,
            RELIABILITY_RATING,
            AFFERENT_COUPLINGS,
            EFFERENT_COUPLINGS
        FROM SONAR_MEASURES 
        WHERE PROJECT_ID = ? 
        ORDER BY ANALYSIS_KEY DESC 
        LIMIT 1
    """, (project_id,))
    measures = db_cursor.fetchone()

    db_cursor.execute("""
        SELECT RULE, COUNT(*) as count 
        FROM SONAR_ISSUES 
        WHERE PROJECT_ID = ? AND TYPE = 'CODE_SMELL' 
        GROUP BY RULE
        ORDER BY count DESC
        LIMIT 5
    """, (project_id,))
    top_smells = db_cursor.fetchall()

    if not measures:
        return None

    return {
        "Quality Attributes (Sonar)": {
            "Maintainability Rating (1=A, 5=E)": measures[6],
            "Reliability Rating (1=A, 5=E)": measures[7],
            "Cyclomatic Complexity": measures[0],
            "Cognitive Complexity": measures[1],
        },
        "Architecture & Coupling (Sonar)": {
            "Architecture Violations": measures[5],
            "Afferent Couplings (Ca)": measures[8],
            "Efferent Couplings (Ce)": measures[9],
        },
        "Code Smells / Anti-patterns (Sonar)": {
            "Total Code Smells": measures[2],
            "Total Bugs": measures[3],
            "Top 5 Specific Smells (Rules)": [f"{r[0]}: {r[1]} db" for r in top_smells]
        }
    }

def main():
    parser = argparse.ArgumentParser(description="Code Architecture Analyzer - DB Auto-Tester")
    # Csak az n paraméter maradt, alapértelmezetten 1 projektet tesztel
    parser.add_argument("-n", type=int, default=1, help="Hány véletlenszerű projektet teszteljen az adatbázisból (alapértelmezett: 1)")
    args = parser.parse_args()

    if not os.path.exists(DB_PATH):
        print(f"Hiba: Nem található az adatbázis fájl ezen az útvonalon: {DB_PATH}", file=sys.stderr)
        print("Kérlek, állítsd be a DB_PATH változót a cli.py fájl elején!", file=sys.stderr)
        sys.exit(1)

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
    except Exception as e:
        print(f"Hiba az adatbázis megnyitásakor: {e}", file=sys.stderr)
        sys.exit(1)

    projects = get_random_projects(cursor, args.n)
    if not projects:
        print("Nem található érvényes Git linkkel rendelkező projekt az adatbázisban.", file=sys.stderr)
        sys.exit(0)

    service = AnalyzerService()

    for idx, (proj_id, proj_key, git_link) in enumerate(projects, 1):
        print(f"\n{'='*60}")
        print(f" TESZT {idx}/{args.n}: {proj_key}")
        print(f" URL: {git_link}")
        print(f"{'='*60}")

        db_expectations = get_db_expectations(cursor, proj_id)
        
        captured_metrics = {}
        def test_callback(event):
            nonlocal captured_metrics
            if event.get("type") == "metrics":
                captured_metrics = event.get("data", {})

        print("\n[+] Elemzés indítása az eszközöddel (AI letiltva)...")
        try:
            service.analyze_project(
                path=git_link,
                source_type="github",
                use_ai=False,
                event_callback=test_callback
            )
        except Exception as e:
            print(f"[-] Hiba az elemzés során: {e}", file=sys.stderr)
            continue

        print("\n" + "-"*60)
        print(" EREDMÉNYEK ÖSSZEHASONLÍTÁSA")
        print("-" * 60)

        print("\n>>> ADATBÁZIS ELVÁRÁSOK (SONARQUBE) <<<")
        if db_expectations:
            print(json.dumps(db_expectations, indent=4, ensure_ascii=False))
        else:
            print("Nincs adat az adatbázisban ehhez a projekthez.")

        print("\n>>> SAJÁT ESZKÖZ EREDMÉNYEI (CLI KIVONAT) <<<")
        if captured_metrics:
            summary = {
                "Global standardized metrics": captured_metrics.get("percentages", {}),
                "Global Antipatterns": captured_metrics.get("antipatterns", {}),
                "Penalties": captured_metrics.get("penalties", {}),
                "Attributes (P1-P7)": captured_metrics.get("attributes", {}),
            }
            print(json.dumps(summary, indent=4, ensure_ascii=False))
        else:
            print("Nem érkezett metrika az eszköztől.")

    conn.close()
    print("\nTesztelés sikeresen befejeződött.")

if __name__ == "__main__":
    main()