"""Tag historical synthetic demo and test fixture records in activity_logs."""
import json
from datetime import datetime
from backend.database.connection import SessionLocal
from backend.database.models import ActivityLog

def main():
    with SessionLocal() as db:
        # Identify synthetic test fixture patterns
        synthetic_emails = [
            "admin@genomeai.lab",
            "admin.act1@genomeai.lab",
            "tech.act1@genomeai.lab",
            "staff@isolated.lab",
            "researcher.test@genomeai.lab",
            "inactive.test@genomeai.lab",
            "intruder@unknown.com",
            "nonexistent_user_987654@genomeai.lab",
            "director@metrodiag.org",
            "admin",
        ]
        
        # Count existing
        total = db.query(ActivityLog).count()
        already_synthetic = db.query(ActivityLog).filter(ActivityLog.is_synthetic == True).count()
        
        # Update matching records
        updated = 0
        for email in synthetic_emails:
            cnt = db.query(ActivityLog).filter(
                ActivityLog.actor_email == email,
                ActivityLog.is_synthetic == False
            ).update({
                "is_synthetic": True,
                "source_type": "test_fixture"
            }, synchronize_session=False)
            updated += cnt

        # Also match test patterns like admin_179... or %.test
        pattern_matches = db.query(ActivityLog).filter(
            (ActivityLog.actor_email.like("admin_179%")) |
            (ActivityLog.actor_email.like("tech_179%")) |
            (ActivityLog.actor_email.like("%@%.test%")),
            ActivityLog.is_synthetic == False
        ).update({
            "is_synthetic": True,
            "source_type": "test_fixture"
        }, synchronize_session=False)
        updated += pattern_matches

        db.commit()

        # Recount
        new_synthetic = db.query(ActivityLog).filter(ActivityLog.is_synthetic == True).count()
        operational = db.query(ActivityLog).filter(ActivityLog.is_synthetic == False).count()
        
        op_records = db.query(
            ActivityLog.id,
            ActivityLog.action_type,
            ActivityLog.actor_name,
            ActivityLog.actor_email,
            ActivityLog.created_at
        ).filter(ActivityLog.is_synthetic == False).order_by(ActivityLog.created_at.desc()).all()

        print(f"Total records: {total}")
        print(f"Updated in this run: {updated}")
        print(f"Total synthetic/test fixtures: {new_synthetic}")
        print(f"Total operational records: {operational}")
        print("\nOperational records remaining:")
        for r in op_records:
            print(f" - [{r.created_at}] {r.action_type} by {r.actor_name} ({r.actor_email})")

if __name__ == "__main__":
    main()
