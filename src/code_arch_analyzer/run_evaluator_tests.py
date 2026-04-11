import sqlite3
import argparse
import sys
import json
import os
from code_arch_analyzer.model.analyzer_service import AnalyzerService

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.path.join(
    BASE_DIR, "tests", "test_data", "technical_debt_dataset", "td_V2.db"
)


def get_random_projects(db_cursor, limit):
    db_cursor.execute(
        """
        SELECT PROJECT_ID, PROJECT_KEY, GIT_LINK
        FROM PROJECTS
        WHERE GIT_LINK IS NOT NULL AND GIT_LINK != ''
        ORDER BY RANDOM()
        LIMIT ?
    """,
        (limit,),
    )
    return db_cursor.fetchall()


def get_db_expectations(db_cursor, project_id):
    # Kivettük az üres architekturális és csatolási metrikákat
    db_cursor.execute(
        """
        SELECT
            sm.COMPLEXITY,
            sm.COGNITIVE_COMPLEXITY,
            sm.CODE_SMELLS,
            sm.BUGS,
            sm.VULNERABILITIES,
            sm.SQALE_RATING,
            sm.RELIABILITY_RATING,
            sa.REVISION
        FROM SONAR_MEASURES sm
        LEFT JOIN SONAR_ANALYSIS sa ON sm.ANALYSIS_KEY = sa.ANALYSIS_KEY AND sm.PROJECT_ID = sa.PROJECT_ID
        WHERE sm.PROJECT_ID = ?
        ORDER BY sm.ANALYSIS_KEY DESC
        LIMIT 1
    """,
        (project_id,),
    )
    measures = db_cursor.fetchone()

    db_cursor.execute(
        """
        SELECT RULE, COUNT(*) as count
        FROM SONAR_ISSUES
        WHERE PROJECT_ID = ? AND TYPE = 'CODE_SMELL'
        GROUP BY RULE
        ORDER BY count DESC
        LIMIT 5
    """,
        (project_id,),
    )
    top_smells = db_cursor.fetchall()

    if not measures:
        return None, None

    expectations = {
        "Quality Attributes (Sonar)": {
            "Maintainability Rating (1=A, 5=E)": measures[5],  # SQALE_RATING
            "Reliability Rating (1=A, 5=E)": measures[6],  # RELIABILITY_RATING
            "Cyclomatic Complexity": measures[0],  # COMPLEXITY
            "Cognitive Complexity": measures[1],  # COGNITIVE_COMPLEXITY
        },
        "Code Smells / Anti-patterns (Sonar)": {
            "Total Code Smells": measures[2],  # CODE_SMELLS
            "Total Bugs": measures[3],  # BUGS
            "Top 5 Specific Smells (Rules)": [f"{r[0]}: {r[1]} db" for r in top_smells],
        },
    }

    revision_hash = measures[7]  # REVISION az utolsó elem
    return expectations, revision_hash


def main():
    parser = argparse.ArgumentParser(
        description="Code Architecture Analyzer - DB Auto-Tester"
    )
    parser.add_argument(
        "-n",
        type=int,
        default=1,
        help="Hány véletlenszerű projektet teszteljen az adatbázisból (alapértelmezett: 1)",
    )
    args = parser.parse_args()

    if not os.path.exists(DB_PATH):
        print(
            f"Hiba: Nem található az adatbázis fájl ezen az útvonalon: {DB_PATH}",
            file=sys.stderr,
        )
        print(
            "Kérlek, állítsd be a DB_PATH változót a cli.py fájl elején!",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
    except Exception as e:
        print(f"Hiba az adatbázis megnyitásakor: {e}", file=sys.stderr)
        sys.exit(1)

    projects = get_random_projects(cursor, args.n)
    if not projects:
        print(
            "Nem található érvényes Git linkkel rendelkező projekt az adatbázisban.",
            file=sys.stderr,
        )
        sys.exit(0)

    service = AnalyzerService()

    for idx, (proj_id, proj_key, git_link) in enumerate(projects, 1):
        print(f"\n{'=' * 60}")
        print(f" TESZT {idx}/{args.n}: {proj_key}", flush=True)

        db_expectations, revision_hash = get_db_expectations(cursor, proj_id)

        # ---------------------------------------------------------
        # URL felépítése: Alap URL vs. Specifikus Commit URL
        # ---------------------------------------------------------
        if revision_hash:
            exact_git_link = f"{git_link.rstrip('/')}/tree/{revision_hash}"
            print(f" URL : {exact_git_link}")
        else:
            exact_git_link = git_link
            print(f" URL (Legfrissebb branch): {exact_git_link}")
            print(
                " [-] Figyelem: Nem található REVISION az adatbázisban, a legfrissebb kód lesz letöltve!"
            )

        print(f"{'=' * 60}")

        captured_metrics = {}

        def test_callback(event):
            nonlocal captured_metrics
            if event.get("type") == "metrics":
                captured_metrics = event.get("data", {})

        # print("\n[+] Elemzés indítása az eszközöddel (AI letiltva)...")
        try:
            # Itt már az exact_git_link-et adjuk át az elemzőnek
            service.analyze_project(
                path=exact_git_link,
                source_type="github",
                use_ai=False,
                event_callback=test_callback,
            )
        except Exception as e:
            print(f"[-] Hiba az elemzés során: {e}", file=sys.stderr)
            continue

        print("\n" + "-" * 60)
        print(" EREDMÉNYEK ÖSSZEHASONLÍTÁSA")
        print("-" * 60)

        print("\n>>> ADATBÁZIS ELVÁRÁSOK (SONARQUBE) <<<")
        if db_expectations:
            print(json.dumps(db_expectations, indent=4, ensure_ascii=False))
        else:
            print("Nincs adat az adatbázisban ehhez a projekthez.")

        print("\n>>> SAJÁT ESZKÖZ EREDMÉNYEI (CLI KIVONAT) <<<")
        if captured_metrics:
            summary = build_minimal_summary(captured_metrics)
            print(json.dumps(summary, indent=4, ensure_ascii=False))
        else:
            print("Nem érkezett metrika az eszköztől.")

    conn.close()


def build_minimal_summary(captured_metrics):
    rule_details = captured_metrics.get("rule_details", {})
    antipatterns = captured_metrics.get("antipatterns", {})

    return {
        "Attributes": captured_metrics.get("attributes", {}),
        "Percentages": captured_metrics.get("percentages", {}),
        "Rule violations count": {
            rule_name: details.get("affected_node_count", 0)
            for rule_name, details in rule_details.items()
        },
        "Node antipattern violations count": {
            "Node_TheBlob_Count": antipatterns.get("Node_TheBlob_Count", 0),
            "Node_LavaFlow_Count": antipatterns.get("Node_LavaFlow_Count", 0),
            "Node_SwissArmyKnife_Count": antipatterns.get(
                "Node_SwissArmyKnife_Count", 0
            ),
        },
        "Global antipatterns passed": {
            "Global_FunctionalDecomp": not bool(
                (antipatterns.get("Global_FunctionalDecomp") or {}).get(
                    "violated", False
                )
            ),
            "Global_Spaghetti": not bool(
                (antipatterns.get("Global_Spaghetti") or {}).get("violated", False)
            ),
            "Global_StovePipe": not bool(
                (antipatterns.get("Global_StovePipe") or {}).get("violated", False)
            ),
        },
    }


if __name__ == "__main__":
    main()
