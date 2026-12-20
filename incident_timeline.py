
import streamlit as st
from datetime import datetime

from config import get_supabase_client


def get_user_cases(user_id):
    """Retrieve cases belonging to the logged-in user."""

    supabase = get_supabase_client()

    response = (
        supabase.table("cases")
        .select("id, case_reference, title")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def add_timeline_event(
    user_id,
    case_id,
    event_title,
    event_description,
    event_datetime,
    source,
):
    """Save a timeline event for a user's case."""

    supabase = get_supabase_client()

    event_data = {
        "user_id": user_id,
        "case_id": case_id,
        "event_title": event_title.strip(),
        "event_description": event_description.strip(),
        "event_datetime": event_datetime,
        "source": source.strip(),
    }

    response = (
        supabase.table("timeline_events")
        .insert(event_data)
        .execute()
    )

    return response.data


def get_timeline_events(user_id, case_id=None):
    """Retrieve timeline events belonging to the logged-in user."""

    supabase = get_supabase_client()

    query = (
        supabase.table("timeline_events")
        .select("*")
        .eq("user_id", user_id)
    )

    if case_id:
        query = query.eq("case_id", case_id)

    response = (
        query
        .order("event_datetime", desc=False)
        .execute()
    )

    return response.data or []


def show_incident_timeline(user):
    """Main Incident Timeline interface."""

    st.title("🕒 Incident Timeline")

    st.caption(
        "Record, organize and review events associated with cyber incidents."
    )

    st.info(
        "Timeline entries are user-submitted incident records. "
        "Their inclusion does not independently verify when an event occurred."
    )

    user_id = user["id"]

    try:
        cases = get_user_cases(user_id)

    except Exception as error:
        st.error(f"Unable to retrieve your cases: {error}")
        return

    if not cases:
        st.warning(
            "No cases found. Create a case in Case Management "
            "before adding timeline events."
        )
        return

    case_options = {
        f"{case['case_reference']} — {case['title']}": case["id"]
        for case in cases
    }

    tab_add, tab_view = st.tabs(
        ["Add Timeline Event", "View Timeline"]
    )

    # -----------------------------------------------------
    # ADD EVENT
    # -----------------------------------------------------

    with tab_add:
        st.subheader("Record a new event")

        with st.form("add_timeline_event_form"):

            selected_case = st.selectbox(
                "Select associated case",
                options=list(case_options.keys()),
            )

            event_title = st.text_input(
                "Event title",
                placeholder="Example: Suspicious message received",
            )

            event_description = st.text_area(
                "Event description",
                placeholder="Describe what happened.",
            )

            event_date = st.date_input(
                "Event date",
            )

            event_time = st.time_input(
                "Event time",
            )

            source = st.text_input(
                "Source or reference",
                placeholder=(
                    "Example: WhatsApp message, email, "
                    "phone call, user statement"
                ),
            )

            submitted = st.form_submit_button(
                "Save Timeline Event",
                type="primary",
            )

        if submitted:

            if not event_title.strip():
                st.error("Please enter an event title.")

            elif not event_description.strip():
                st.error("Please enter an event description.")

            else:
                try:
                    event_datetime = datetime.combine(
                        event_date,
                        event_time,
                    ).isoformat()

                    add_timeline_event(
                        user_id=user_id,
                        case_id=case_options[selected_case],
                        event_title=event_title,
                        event_description=event_description,
                        event_datetime=event_datetime,
                        source=source,
                    )

                    st.success("Timeline event saved successfully.")
                    st.rerun()

                except Exception as error:
                    st.error(
                        f"Unable to save timeline event: {error}"
                    )

    # -----------------------------------------------------
    # VIEW TIMELINE
    # -----------------------------------------------------

    with tab_view:
        st.subheader("Incident event history")

        filter_case = st.selectbox(
            "Filter timeline by case",
            options=["All Cases"] + list(case_options.keys()),
            key="timeline_filter_case",
        )

        selected_case_id = (
            case_options[filter_case]
            if filter_case != "All Cases"
            else None
        )

        try:
            events = get_timeline_events(
                user_id,
                selected_case_id,
            )

            if not events:
                st.info(
                    "No timeline events found for the selected case."
                )

            else:
                st.write(f"**Total events: {len(events)}**")

                case_names = {
                    case["id"]: (
                        f"{case['case_reference']} — {case['title']}"
                    )
                    for case in cases
                }

                for index, event in enumerate(events, start=1):

                    event_date_time = event.get(
                        "event_datetime",
                        "Date unavailable",
                    )

                    case_name = case_names.get(
                        event.get("case_id"),
                        "Unknown case",
                    )

                    with st.container(border=True):

                        st.markdown(
                            f"### {index}. {event.get('event_title', 'Untitled event')}"
                        )

                        st.caption(
                            f"📅 {event_date_time} | "
                            f"📁 {case_name}"
                        )

                        st.write(
                            event.get(
                                "event_description",
                                "No description available.",
                            )
                        )

                        st.write(
                            f"**Source / Reference:** "
                            f"{event.get('source') or 'Not provided'}"
                        )

        except Exception as error:
            st.error(
                f"Unable to retrieve timeline events: {error}"
            )
