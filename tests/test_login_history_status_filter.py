from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import ActivityLog, Base
from backend.services.activity_logger import query_activities


def test_login_history_status_filter_keeps_records_and_paginates_filtered_results():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()

    events = [
        ("login-success", "LOGIN_SUCCESS", "SUCCESS"),
        ("case-success", "CASE_OPENED", "SUCCESS"),
        ("case-failure", "CASE_OPENED", "FAILURE"),
        ("analysis-failure", "ANALYSIS_FAILED", "FAILURE"),
    ]
    for index, (activity_id, action_type, status) in enumerate(events):
        session.add(
            ActivityLog(
                activity_id=activity_id,
                lab_id=1,
                user_id=7,
                actor_name="Researcher",
                action_type=action_type,
                status=status,
                is_synthetic=False,
                created_at=datetime(2026, 1, 1, 0, index, tzinfo=timezone.utc),
            )
        )
    session.commit()

    successful_page, successful_total = query_activities(
        lab_id=1,
        caller_role="Administrator",
        caller_user_id=7,
        status="SUCCESS",
        page=1,
        limit=1,
        db=session,
    )
    successful_page_2, successful_total_2 = query_activities(
        lab_id=1,
        caller_role="Administrator",
        caller_user_id=7,
        status="SUCCESS",
        page=2,
        limit=1,
        db=session,
    )
    failed_events, failed_total = query_activities(
        lab_id=1,
        caller_role="Administrator",
        caller_user_id=7,
        status="FAILURE",
        page=1,
        limit=20,
        db=session,
    )

    assert successful_total == successful_total_2 == 2
    assert {successful_page[0]["action_type"], successful_page_2[0]["action_type"]} == {
        "LOGIN_SUCCESS",
        "CASE_OPENED",
    }
    assert all(event["status"] == "SUCCESS" for event in successful_page + successful_page_2)
    assert failed_total == 2
    assert {event["action_type"] for event in failed_events} == {"CASE_OPENED", "ANALYSIS_FAILED"}
    assert session.query(ActivityLog).count() == 4

    session.close()
    engine.dispose()
