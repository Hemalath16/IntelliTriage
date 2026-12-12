from datetime import datetime, timezone
from uuid import UUID

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.doctor_availability_service import (
    availability_label,
    schedule_is_active
)


doctor_routing_bp = Blueprint("doctor_routing", __name__)


def _context():
    user, error = verify_user()

    if error:
        return None, None, None, (
            jsonify({"error": error}),
            401
        )

    try:
        client = get_admin_client()

        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        role = (role_result.data or {}).get("role")

        if role not in {"nurse", "doctor"}:
            return None, None, None, (
                jsonify({"error": "Nurse or doctor access required"}),
                403
            )

        profile = (
            client.table("staff_profiles")
            .select("approval_status")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
            .data or {}
        )

        if profile.get("approval_status") != "approved":
            return None, None, None, (
                jsonify({"error": "Approved staff profile required"}),
                403
            )

        return user, role, client, None

    except Exception as exc:
        print("DOCTOR ROUTING AUTH ERROR:", repr(exc))

        return None, None, None, (
            jsonify({"error": "Unable to verify staff permissions"}),
            500
        )


def _uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _approved_mapping(client, presentation_key):
    result = (
        client.table("clinical_specialty_routes")
        .select(
            "id, presentation_key, department, speciality, source_reference"
        )
        .eq("presentation_key", presentation_key)
        .eq("approval_status", "APPROVED")
        .eq("is_active", True)
        .maybe_single()
        .execute()
    )

    return result.data


@doctor_routing_bp.get("/api/nurse/clinical-routes")
def list_approved_clinical_routes():

    user, role, client, failure = _context()

    if failure:
        return failure

    try:
        result = (
            client.table("clinical_specialty_routes")
            .select(
                "presentation_key, department, speciality, source_reference"
            )
            .eq("approval_status", "APPROVED")
            .eq("is_active", True)
            .order("presentation_key")
            .execute()
        )

        return jsonify({
            "routes": result.data or []
        }), 200

    except Exception as exc:
        print("LIST APPROVED ROUTES ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve approved speciality routes"
        }), 500


@doctor_routing_bp.post("/api/nurse/doctor-recommendations")
def recommend_doctors():

    user, role, client, failure = _context()

    if failure:
        return failure

    if role != "nurse":
        return jsonify({
            "error": "Only nurses can request nurse-facing doctor recommendations"
        }), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "JSON request body is required"
        }), 400

    key = data.get("presentation_key")

    if not isinstance(key, str) or not key.strip():
        return jsonify({
            "error": "An approved presentation_key is required"
        }), 400

    try:
        mapping = _approved_mapping(client, key.strip().lower())

        if not mapping:
            return jsonify({
                "recommendation_status": "AWAITING_CLINICAL_MAPPING",
                "message": (
                    "No active, clinically approved speciality mapping "
                    "exists for this presentation."
                ),
                "available_doctors": [],
                "other_doctors": [],
            }), 200

        doctor_result = (
            client.table("staff_profiles")
            .select(
                "user_id, staff_code, full_name, qualification, specialization"
            )
            .eq("role", "doctor")
            .eq("approval_status", "approved")
            .execute()
        )

        candidates = [
            doctor
            for doctor in (doctor_result.data or [])
            if str(doctor.get("specialization") or "").strip().casefold()
            == str(mapping.get("speciality") or "").strip().casefold()
        ]

        ids = [str(row["user_id"]) for row in candidates]

        avail_by_id = {}
        schedules_by_id = {}
        open_assignment_doctors = set()

        if ids:
            avail_result = (
                client.table("doctor_availability")
                .select(
                    "doctor_user_id, availability_status, "
                    "expected_available_at, reason, updated_at"
                )
                .in_("doctor_user_id", ids)
                .execute()
            )

            avail_by_id = {
                str(row["doctor_user_id"]): row
                for row in (avail_result.data or [])
            }

            schedule_result = (
                client.table("doctor_schedules")
                .select(
                    "doctor_user_id, day_of_week, start_time, "
                    "end_time, timezone, is_active"
                )
                .in_("doctor_user_id", ids)
                .eq("is_active", True)
                .execute()
            )

            for row in schedule_result.data or []:
                schedules_by_id.setdefault(
                    str(row["doctor_user_id"]), []
                ).append(row)

            active_assignment_result = (
                client.table("doctor_assignments")
                .select("doctor_user_id, assignment_status")
                .in_("doctor_user_id", ids)
                .in_("assignment_status", ["REQUESTED", "ACCEPTED"])
                .execute()
            )

            open_assignment_doctors = {
                str(row["doctor_user_id"])
                for row in (active_assignment_result.data or [])
            }

        available = []
        other = []

        now = datetime.now(timezone.utc)

        for doctor in candidates:
            doctor_id = str(doctor["user_id"])

            availability = avail_by_id.get(doctor_id)
            status = availability_label(availability)

            active_shift = any(
                schedule_is_active(schedule, now)
                for schedule in schedules_by_id.get(doctor_id, [])
            )

            item = {
                **doctor,
                "availability_status": status,
                "expected_available_at": (
                    availability or {}
                ).get("expected_available_at"),
                "availability_reason": (
                    availability or {}
                ).get("reason"),
                "schedule_active_now": active_shift,
                "has_open_assignment": (
                    doctor_id in open_assignment_doctors
                ),
            }

            if (
                status == "AVAILABLE"
                and active_shift
                and doctor_id not in open_assignment_doctors
            ):
                available.append(item)

            else:
                if doctor_id in open_assignment_doctors:
                    item["routing_note"] = (
                        "Doctor already has a pending or accepted assignment."
                    )

                elif status == "AVAILABLE" and not schedules_by_id.get(doctor_id):
                    item["routing_note"] = (
                        "No active schedule is recorded."
                    )

                elif status == "AVAILABLE":
                    item["routing_note"] = (
                        "Doctor is marked available but is outside "
                        "a recorded active shift."
                    )

                else:
                    item["routing_note"] = (
                        "Doctor is not currently marked as available."
                    )

                other.append(item)

        return jsonify({
            "recommendation_status": (
                "MATCHED"
                if available
                else "NO_CURRENTLY_AVAILABLE_DOCTOR"
            ),
            "mapping": mapping,
            "available_doctors": available,
            "other_doctors": other,
            "requires_nurse_confirmation": True,
            "availability_checked_at": now.isoformat(),
        }), 200

    except Exception as exc:
        print("DOCTOR RECOMMENDATION ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to generate doctor recommendations"
        }), 500


@doctor_routing_bp.post("/api/nurse/doctor-assignments")
def request_doctor_assignment():

    user, role, client, failure = _context()

    if failure:
        return failure

    if role != "nurse":
        return jsonify({
            "error": "Only nurses can request a doctor assignment"
        }), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "JSON request body is required"
        }), 400

    patient_id = _uuid(data.get("patient_id"))
    visit_id = _uuid(data.get("visit_id"))
    doctor_user_id = _uuid(data.get("doctor_user_id"))

    assessment_id = (
        _uuid(data.get("assessment_id"))
        if data.get("assessment_id")
        else None
    )

    presentation_key = data.get("presentation_key")

    if not patient_id or not visit_id or not doctor_user_id:
        return jsonify({
            "error": (
                "Valid patient_id, visit_id and doctor_user_id are required"
            )
        }), 400

    if not isinstance(presentation_key, str) or not presentation_key.strip():
        return jsonify({
            "error": "Approved presentation_key is required"
        }), 400

    try:
        mapping = _approved_mapping(
            client,
            presentation_key.strip().lower()
        )

        if not mapping:
            return jsonify({
                "error": (
                    "No approved speciality mapping exists for this presentation"
                )
            }), 409

        visit_result = (
            client.table("visits")
            .select("id, patient_id")
            .eq("id", visit_id)
            .maybe_single()
            .execute()
        )

        visit = visit_result.data

        if not visit or str(visit.get("patient_id")) != patient_id:
            return jsonify({
                "error": "Visit does not belong to the selected patient"
            }), 400

        doctor_result = (
            client.table("staff_profiles")
            .select(
                "user_id, full_name, specialization, approval_status, role"
            )
            .eq("user_id", doctor_user_id)
            .maybe_single()
            .execute()
        )

        doctor = doctor_result.data

        if (
            not doctor
            or doctor.get("role") != "doctor"
            or doctor.get("approval_status") != "approved"
        ):
            return jsonify({
                "error": "Selected doctor is not an approved doctor"
            }), 409

        if (
            str(doctor.get("specialization") or "").strip().casefold()
            != str(mapping.get("speciality") or "").strip().casefold()
        ):
            return jsonify({
                "error": (
                    "Selected doctor does not match the approved "
                    "speciality mapping"
                )
            }), 409

        availability_result = (
            client.table("doctor_availability")
            .select("availability_status")
            .eq("doctor_user_id", doctor_user_id)
            .maybe_single()
            .execute()
        )

        status = availability_label(availability_result.data)

        if status != "AVAILABLE":
            return jsonify({
                "error": (
                    "The selected doctor is no longer marked as available. "
                    "Refresh recommendations."
                ),
                "current_availability": status,
            }), 409

        schedule_result = (
            client.table("doctor_schedules")
            .select(
                "doctor_user_id, day_of_week, start_time, "
                "end_time, timezone, is_active"
            )
            .eq("doctor_user_id", doctor_user_id)
            .eq("is_active", True)
            .execute()
        )

        now = datetime.now(timezone.utc)

        if not any(
            schedule_is_active(row, now)
            for row in (schedule_result.data or [])
        ):
            return jsonify({
                "error": (
                    "The doctor has no active schedule at this time. "
                    "Refresh recommendations."
                )
            }), 409

        active_assignment_result = (
            client.table("doctor_assignments")
            .select("id")
            .eq("doctor_user_id", doctor_user_id)
            .in_("assignment_status", ["REQUESTED", "ACCEPTED"])
            .limit(1)
            .execute()
        )

        if active_assignment_result.data:
            return jsonify({
                "error": (
                    "The selected doctor already has a pending or "
                    "accepted assignment. Refresh recommendations."
                )
            }), 409

        assignment = {
            "patient_id": patient_id,
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "doctor_user_id": doctor_user_id,
            "speciality": mapping["speciality"],
            "department": mapping["department"],
            "presentation_key": presentation_key.strip().lower(),
            "routing_reason": (
                "Matched using an active, clinically approved speciality "
                "route and current doctor availability."
            ),
            "availability_status_at_assignment": status,
            "assignment_status": "REQUESTED",
            "assigned_by": str(user.id),
        }

        saved = (
            client.table("doctor_assignments")
            .insert(assignment)
            .execute()
        )

        return jsonify({
            "message": (
                "Doctor assignment request created. "
                "Doctor confirmation is still required."
            ),
            "assignment": (saved.data or [assignment])[0],
        }), 201

    except Exception as exc:
        print("DOCTOR ASSIGNMENT ERROR:", repr(exc))

        error_text = str(exc).lower()

        if (
            "uq_doctor_assignments_one_active_per_doctor" in error_text
            or "duplicate key value violates unique constraint" in error_text
        ):
            return jsonify({
                "error": (
                    "This doctor already has a pending or accepted assignment. "
                    "Refresh recommendations."
                )
            }), 409

        return jsonify({
            "error": "Unable to create doctor assignment request"
        }), 500


@doctor_routing_bp.patch(
    "/api/doctor/assignments/<assignment_id>/respond"
)
def respond_to_assignment(assignment_id):

    user, role, client, failure = _context()

    if failure:
        return failure

    if role != "doctor":
        return jsonify({
            "error": "Only doctors can respond to assignment requests"
        }), 403

    assignment_id = _uuid(assignment_id)

    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400

    data = request.get_json(silent=True) or {}

    decision = str(data.get("decision") or "").upper()

    if decision not in {"ACCEPTED", "DECLINED"}:
        return jsonify({
            "error": "decision must be ACCEPTED or DECLINED"
        }), 400

    note = data.get("note")

    if note is not None and not isinstance(note, str):
        return jsonify({
            "error": "note must be text"
        }), 400

    try:
        if decision == "ACCEPTED":
            availability_result = (
                client.table("doctor_availability")
                .select("availability_status")
                .eq("doctor_user_id", str(user.id))
                .maybe_single()
                .execute()
            )

            if availability_label(availability_result.data) != "AVAILABLE":
                return jsonify({
                    "error": (
                        "Your current availability is not AVAILABLE. "
                        "Update status before accepting."
                    )
                }), 409

            schedules = (
                client.table("doctor_schedules")
                .select(
                    "doctor_user_id, day_of_week, start_time, "
                    "end_time, timezone, is_active"
                )
                .eq("doctor_user_id", str(user.id))
                .eq("is_active", True)
                .execute()
                .data or []
            )

            if not any(
                schedule_is_active(row, datetime.now(timezone.utc))
                for row in schedules
            ):
                return jsonify({
                    "error": "No active duty schedule covers the current time."
                }), 409

        if decision == "ACCEPTED":
            other_active_result = (
                client.table("doctor_assignments")
                .select("id")
                .eq("doctor_user_id", str(user.id))
                .in_("assignment_status", ["REQUESTED", "ACCEPTED"])
                .execute()
            )

            has_other_active = any(
                str(row.get("id")) != assignment_id
                for row in (other_active_result.data or [])
            )

            if has_other_active:
                return jsonify({
                    "error": (
                        "You already have another pending or accepted assignment. "
                        "Complete or decline it before accepting another request."
                    )
                }), 409

        result = (
            client.table("doctor_assignments")
            .update({
                "assignment_status": decision,
                "doctor_response_at": (
                    datetime.now(timezone.utc).isoformat()
                ),
                "doctor_response_note": note,
            })
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .eq("assignment_status", "REQUESTED")
            .execute()
        )

        if not result.data:
            return jsonify({
                "error": "Pending assignment request not found"
            }), 404

        return jsonify({
            "message": f"Assignment {decision.lower()}",
            "assignment": result.data
        }), 200

    except Exception as exc:
        print("DOCTOR ASSIGNMENT RESPONSE ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to update assignment response"
        }), 500


@doctor_routing_bp.patch(
    "/api/doctor/assignments/<assignment_id>/complete"
)
def complete_doctor_assignment(assignment_id):

    user, role, client, failure = _context()

    if failure:
        return failure

    if role != "doctor":
        return jsonify({
            "error": "Only doctors can complete their assignments"
        }), 403

    assignment_id = _uuid(assignment_id)

    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400

    try:
        result = (
            client.table("doctor_assignments")
            .update({
                "assignment_status": "COMPLETED",
                "doctor_response_at": (
                    datetime.now(timezone.utc).isoformat()
                ),
            })
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .eq("assignment_status", "ACCEPTED")
            .execute()
        )

        if not result.data:
            return jsonify({
                "error": "Accepted assignment was not found"
            }), 404

        return jsonify({
            "message": "Assignment marked completed",
            "assignment": result.data
        }), 200

    except Exception as exc:
        print("COMPLETE DOCTOR ASSIGNMENT ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to complete doctor assignment"
        }), 500


@doctor_routing_bp.get("/api/doctor/assignments/me")
def my_assignment_requests():

    user, role, client, failure = _context()

    if failure:
        return failure

    if role != "doctor":
        return jsonify({
            "error": "Only doctors can view their assignment requests"
        }), 403

    try:
        # This filter ensures Doctor A never receives Doctor B's assignments.
        result = (
            client.table("doctor_assignments")
            .select(
                "id, patient_id, visit_id, assessment_id, speciality, "
                "department, presentation_key, routing_reason, "
                "assignment_status, created_at"
            )
            .eq("doctor_user_id", str(user.id))
            .order("created_at", desc=True)
            .execute()
        )

        records = result.data or []

        patient_ids = sorted({
            str(row["patient_id"])
            for row in records
            if row.get("patient_id")
        })

        patient_map = {}

        if patient_ids:
            patient_result = (
                client.table("patients")
                .select(
                    "id, patient_code, first_name, last_name"
                )
                .in_("id", patient_ids)
                .execute()
            )

            patient_map = {
                str(row["id"]): row
                for row in (patient_result.data or [])
            }

        for record in records:
            record["patient"] = patient_map.get(
                str(record.get("patient_id")),
                {}
            )

        # Count distinct patients mapped to this doctor.
        distinct_patient_ids = {
            str(record["patient_id"])
            for record in records
            if record.get("patient_id")
        }

        # Count assignment statuses from this doctor's own records.
        requested_count = sum(
            1
            for record in records
            if record.get("assignment_status") == "REQUESTED"
        )

        accepted_count = sum(
            1
            for record in records
            if record.get("assignment_status") == "ACCEPTED"
        )

        # Emergency count is based ONLY on a saved triage_assessment.
        # Disease prediction candidates and model scores are never used.
        assessment_ids = sorted({
            str(record["assessment_id"])
            for record in records
            if record.get("assessment_id")
        })

        emergency_count = 0

        if assessment_ids:
            saved_assessments = (
                client.table("triage_assessments")
                .select(
                    "id, patient_id, visit_id, urgency_level"
                )
                .in_("id", assessment_ids)
                .execute()
                .data or []
            )

            expected_by_assessment = {
                str(record["assessment_id"]): (
                    str(record.get("patient_id")),
                    str(record.get("visit_id")),
                )
                for record in records
                if record.get("assessment_id")
            }

            emergency_ids = set()

            for assessment in saved_assessments:
                assessment_id = str(assessment.get("id"))

                expected_pair = expected_by_assessment.get(
                    assessment_id
                )

                actual_pair = (
                    str(assessment.get("patient_id")),
                    str(assessment.get("visit_id")),
                )

                urgency = str(
                    assessment.get("urgency_level") or ""
                )

                if (
                    expected_pair == actual_pair
                    and urgency.casefold() == "emergency"
                ):
                    emergency_ids.add(assessment_id)

            emergency_count = len(emergency_ids)

        return jsonify({
            "assignments": records,
            "dashboard_counts": {
                "distinct_mapped_patients": len(distinct_patient_ids),
                "requested_assignments": requested_count,
                "accepted_assignments": accepted_count,
                "saved_emergency_cases": emergency_count,
            },
        }), 200

    except Exception as exc:
        print("GET DOCTOR ASSIGNMENT REQUESTS ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve assignment requests"
        }), 500