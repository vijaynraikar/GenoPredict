"""Explicit, Opt-In Demo Data Seeding Script for GenomeAI Development & Testing.

[WARNING: DEMO DATA SEEDING - NOT FOR PRODUCTION USE]
This script seeds fictional demonstration patients and mock cases for testing
and evaluation purposes only. It is DISABLED BY DEFAULT in production.

Usage:
    python scripts/seed_demo_data.py --confirm
    python scripts/seed_demo_data.py --confirm --lab-id 1
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from backend.database.connection import SessionLocal
from backend.database.crud import seed_mock_patients
from backend.database.models import Laboratory, User

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("genomeai.seed_demo")


def main():
    parser = argparse.ArgumentParser(
        description="Explicit Opt-in Demo Data Seeding Tool (DISABLED BY DEFAULT IN PRODUCTION)"
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Explicitly confirm intent to seed fictional demo patient records into the database",
    )
    parser.add_argument(
        "--lab-id",
        type=int,
        default=None,
        help="Target Laboratory ID to seed demo patients under (default: first available lab)",
    )
    parser.add_argument(
        "--full-193",
        action="store_true",
        help="Seed full 193 distinct demo patients and re-align 193 demo cases",
    )
    parser.add_argument(
        "--full-200",
        action="store_true",
        default=True,
        help="Seed full 200 distinct demo patients and re-align demo cases (default: True)",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=200,
        help="Target number of demo patients to seed (default: 200)",
    )

    args = parser.parse_args()

    if not args.confirm:
        print("\n" + "=" * 65)
        print(" [SAFETY NOTICE] DEMO DATA SEEDING ABORTED")
        print("=" * 65)
        print(" GenomeAI production does not preload fabricated or fictional data.")
        print(" To explicitly opt into seeding fictional patients for development:")
        print("     python scripts/seed_demo_data.py --confirm")
        print("=" * 65 + "\n")
        sys.exit(1)

    print("\n[OPT-IN DEMO SEEDING STARTED]")
    with SessionLocal() as db:
        first_lab = None
        if args.lab_id:
            first_lab = db.query(Laboratory).filter(Laboratory.lab_id == args.lab_id).first()
            if not first_lab:
                print(f"Error: Laboratory with lab_id={args.lab_id} not found.")
                sys.exit(1)
        else:
            first_lab = db.query(Laboratory).first()
            if not first_lab:
                print("Error: No laboratory found in database. Please register a lab first.")
                sys.exit(1)

        lab_id = first_lab.lab_id
        print(f"Target Laboratory: {first_lab.laboratory_name} (ID: {lab_id})")

        if args.full_200 or args.full_193 or args.count >= 200:
            from scripts.generate_193_demo_dataset import execute_seed_and_migration
            execute_seed_and_migration(target_count=args.count)
        else:
            seeded = seed_mock_patients(db, lab_id=lab_id)
            print(f"[OK] Completed: Seeded {seeded} fictional demo patient records.")
        print("[DEMO DATA SEEDING COMPLETE]\n")


if __name__ == "__main__":
    main()
