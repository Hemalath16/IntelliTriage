from pathlib import Path
import re


def patch_doctor_routing(path: Path) -> None:
    text = path.read_text(encoding="utf-8")

    if "open_assignment_doctors" not in text:
        old = '''        avail_by_id = {}
        schedules_by_id = {}
        if ids:
            avail_result = (
                client.table("doctor_availability")
                .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
                .in_("doctor_user_id", ids)
                .execute()
            )
            avail_by_id = {str(row["doctor_user_id"]): row for row in (avail_result.data or [])}
            schedule_result = (
                client.table("doctor_schedules")
                .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
                .in_("doctor_user_id", ids)
                .eq("is_active", True)
                .execute()
            )
            for row in schedule_result.data or []:
                schedules_by_id.setdefault(str(row["doctor_user_id"]), []).append(row)
'''
        new = '''        avail_by_id = {}
        schedules_by_id = {}
        open_assignment_doctors = set()
        if ids:
            avail_result = (
                client.table("doctor_availability")
                .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
                .in_("doctor_user_id", ids)
                .execute()
            )
            avail_by_id = {str(row["doctor_user_id"]): row for row in (avail_result.data or [])}
            schedule_result = (
                client.table("doctor_schedules")
                .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
                .in_("doctor_user_id", ids)
                .eq("is_active", True)
                .execute()
            )
            for row in schedule_result.data or []:
                schedules_by_id.setdefault(str(row["doctor_user_id"]), []).append(row)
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
'''
        if old not in text:
            raise RuntimeError("Could not locate the expected doctor recommendation availability block. No backend file was changed.")
        text = text.replace(old, new, 1)

        old = '''                "availability_reason": (availability or {}).get("reason"),
                "schedule_active_now": active_shift,
            }
            if status == "AVAILABLE" and active_shift:
                available.append(item)
            else:
                if status == "AVAILABLE" and not schedules_by_id.get(doctor_id):
                    item["routing_note"] = "No active schedule is recorded."
                elif status == "AVAILABLE":
                    item["routing_note"] = "Doctor is marked available but is outside a recorded active shift."
                else:
                    item["routing_note"] = "Doctor is not currently marked as available."
                other.append(item)
'''
        new = '''                "availability_reason": (availability or {}).get("reason"),
                "schedule_active_now": active_shift,
                "has_open_assignment": doctor_id in open_assignment_doctors,
            }
            if status == "AVAILABLE" and active_shift and doctor_id not in open_assignment_doctors:
                available.append(item)
            else:
                if doctor_id in open_assignment_doctors:
                    item["routing_note"] = "Doctor already has a pending or accepted assignment."
                elif status == "AVAILABLE" and not schedules_by_id.get(doctor_id):
                    item["routing_note"] = "No active schedule is recorded."
                elif status == "AVAILABLE":
                    item["routing_note"] = "Doctor is marked available but is outside a recorded active shift."
                else:
                    item["routing_note"] = "Doctor is not currently marked as available."
                other.append(item)
'''
        if old not in text:
            raise RuntimeError("Could not locate the expected doctor recommendation eligibility block. No backend file was changed.")
        text = text.replace(old, new, 1)

    if "already has a pending or accepted assignment. refresh recommendations." not in text.lower():
        old = '''        assignment = {
            "patient_id": patient_id,
'''
        new = '''        active_assignment_result = (
            client.table("doctor_assignments")
            .select("id")
            .eq("doctor_user_id", doctor_user_id)
            .in_("assignment_status", ["REQUESTED", "ACCEPTED"])
            .limit(1)
            .execute()
        )
        if active_assignment_result.data:
            return jsonify({
                "error": "The selected doctor already has a pending or accepted assignment. Refresh recommendations."
            }), 409

        assignment = {
            "patient_id": patient_id,
'''
        if old not in text:
            raise RuntimeError("Could not locate the doctor assignment insert block. No backend file was changed.")
        text = text.replace(old, new, 1)

    # If the partial unique index catches two nearly simultaneous requests,
    # return a conflict response rather than a generic server error.
    if "uq_doctor_assignments_one_active_per_doctor" not in text:
        old_error = """    except Exception as exc:
        print("DOCTOR ASSIGNMENT ERROR:", repr(exc))
        return jsonify({"error": "Unable to create doctor assignment request"}), 500
"""
        new_error = """    except Exception as exc:
        print("DOCTOR ASSIGNMENT ERROR:", repr(exc))
        error_text = str(exc).lower()
        if (
            "uq_doctor_assignments_one_active_per_doctor" in error_text
            or "duplicate key value violates unique constraint" in error_text
        ):
            return jsonify({
                "error": "This doctor already has a pending or accepted assignment. Refresh recommendations."
            }), 409
        return jsonify({"error": "Unable to create doctor assignment request"}), 500
"""
        if old_error not in text:
            raise RuntimeError("Could not locate the doctor assignment error handler. No backend file was changed.")
        text = text.replace(old_error, new_error, 1)

    if "another pending or accepted assignment. complete or decline it" not in text.lower():
        marker = (
            '        result = (\n'
            '            client.table("doctor_assignments")\n'
            '            .update({\n'
            '                "assignment_status": decision,\n'
        )
        guard = (
            '        if decision == "ACCEPTED":\n'
            '            other_active_result = (\n'
            '                client.table("doctor_assignments")\n'
            '                .select("id")\n'
            '                .eq("doctor_user_id", str(user.id))\n'
            '                .in_("assignment_status", ["REQUESTED", "ACCEPTED"])\n'
            '                .execute()\n'
            '            )\n'
            '            has_other_active = any(\n'
            '                str(row.get("id")) != assignment_id\n'
            '                for row in (other_active_result.data or [])\n'
            '            )\n'
            '            if has_other_active:\n'
            '                return jsonify({\n'
            '                    "error": "You already have another pending or accepted assignment. Complete or decline it before accepting another request."\n'
            '                }), 409\n'
            '\n'
            '        result = (\n'
            '            client.table("doctor_assignments")\n'
            '            .update({\n'
            '                "assignment_status": decision,\n'
        )
        if marker not in text:
            raise RuntimeError("Could not locate the doctor assignment response update block. No backend file was changed.")
        text = text.replace(marker, guard, 1)

    if "doctor/assignments/<assignment_id>/complete" not in text:
        marker = '''@doctor_routing_bp.get("/api/doctor/assignments/me")
def my_assignment_requests():
'''
        insertion = '''@doctor_routing_bp.patch("/api/doctor/assignments/<assignment_id>/complete")
def complete_doctor_assignment(assignment_id):
    """Let the assigned doctor close an accepted operational assignment."""
    user, role, client, failure = _context()
    if failure:
        return failure
    if role != "doctor":
        return jsonify({"error": "Only doctors can complete their assignments"}), 403

    assignment_id = _uuid(assignment_id)
    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400

    try:
        result = (
            client.table("doctor_assignments")
            .update({
                "assignment_status": "COMPLETED",
                "doctor_response_at": datetime.now(timezone.utc).isoformat(),
            })
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .eq("assignment_status", "ACCEPTED")
            .execute()
        )
        if not result.data:
            return jsonify({"error": "Accepted assignment was not found"}), 404
        return jsonify({"message": "Assignment marked completed", "assignment": result.data}), 200
    except Exception as exc:
        print("COMPLETE DOCTOR ASSIGNMENT ERROR:", repr(exc))
        return jsonify({"error": "Unable to complete doctor assignment"}), 500


'''
        if marker not in text:
            raise RuntimeError("Could not locate doctor assignment list route to add completion endpoint. No backend file was changed.")
        text = text.replace(marker, insertion + marker, 1)

    path.write_text(text, encoding="utf-8", newline="\n")


def fix_visit_creation_conflict(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if "<<<<<<<" not in text and ">>>>>>>" not in text:
        return
    pattern = re.compile(
        r"<<<<<<< HEAD\s*"
        r"const accessToken = sessionStorage\.getItem\(\"intellitriage_access_token\"\);\s*"
        r"=======\s*"
        r"// Use the same token key as Login\.jsx\.\s*"
        r"const getAccessToken = \(\) =>\s*sessionStorage\.getItem\(\"intellitriage_access_token\"\) \|\| \"\";\s*"
        r">>>>>>> [0-9a-f]+",
        re.MULTILINE,
    )
    replacement = '  // Use the same access-token key as Login.jsx.\n  const getAccessToken = () =>\n    sessionStorage.getItem("intellitriage_access_token") || "";'
    updated, count = pattern.subn(replacement, text, count=1)
    if count != 1:
        raise RuntimeError("VisitCreation.jsx contains conflict markers, but the expected token conflict block was not found. Review it manually; no file was changed.")
    if "<<<<<<<" in updated or ">>>>>>>" in updated:
        raise RuntimeError("Unresolved merge conflict markers remain in VisitCreation.jsx. No file was changed.")
    path.write_text(updated, encoding="utf-8", newline="\n")


def fix_schedule_weekday_comment(path: Path) -> None:
    """Align the migration's day-of-week documentation with Python/React."""
    text = path.read_text(encoding="utf-8")
    wrong = """    -- PostgreSQL convention:
    -- Sunday = 0, Monday = 1, ... Saturday = 6.
"""
    correct = """    -- React/Python convention:
    -- Monday = 0, Tuesday = 1, ... Sunday = 6.
"""
    if correct in text:
        return
    if wrong not in text:
        raise RuntimeError(
            "Could not find the known weekday comment in 20261211_nurse_routing_availability.sql. "
            "No SQL file was changed. Review the migration manually."
        )
    path.write_text(text.replace(wrong, correct, 1), encoding="utf-8", newline="\n")


def patch_nurse_dashboard_directory_status(path: Path) -> None:
    """Expose schedule and active-assignment eligibility in the nurse directory."""
    text = path.read_text(encoding="utf-8")
    if '"routing_status": routing_status' in text:
        return

    old_import = "from services.doctor_availability_service import availability_label\n"
    new_import = "from services.doctor_availability_service import availability_label, schedule_is_active\n"
    if old_import not in text:
        raise RuntimeError("Could not find the expected availability-service import in nurse_dashboard.py. No file was changed.")
    text = text.replace(old_import, new_import, 1)

    old_block = '''        availability_by_id = {}
        if doctor_ids:
            availability_result = (
                client.table("doctor_availability")
                .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
                .in_("doctor_user_id", doctor_ids)
                .execute()
            )
            availability_by_id = {
                str(row["doctor_user_id"]): row
                for row in (availability_result.data or [])
            }

        for doctor in doctors:
            status_record = availability_by_id.get(str(doctor["user_id"]))
            doctor["availability"] = {
                "status": availability_label(status_record),
                "expected_available_at": (status_record or {}).get("expected_available_at"),
                "reason": (status_record or {}).get("reason"),
                "updated_at": (status_record or {}).get("updated_at"),
            }
'''
    new_block = '''        availability_by_id = {}
        schedules_by_id = {}
        assignment_by_id = {}
        now_utc = datetime.now(timezone.utc)
        if doctor_ids:
            availability_result = (
                client.table("doctor_availability")
                .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
                .in_("doctor_user_id", doctor_ids)
                .execute()
            )
            availability_by_id = {
                str(row["doctor_user_id"]): row
                for row in (availability_result.data or [])
            }

            schedule_result = (
                client.table("doctor_schedules")
                .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
                .in_("doctor_user_id", doctor_ids)
                .eq("is_active", True)
                .execute()
            )
            for row in schedule_result.data or []:
                schedules_by_id.setdefault(str(row["doctor_user_id"]), []).append(row)

            assignment_result = (
                client.table("doctor_assignments")
                .select("doctor_user_id, assignment_status")
                .in_("doctor_user_id", doctor_ids)
                .in_("assignment_status", ["REQUESTED", "ACCEPTED"])
                .execute()
            )
            for row in assignment_result.data or []:
                doctor_id = str(row["doctor_user_id"])
                current = assignment_by_id.get(doctor_id)
                if row.get("assignment_status") == "ACCEPTED" or current is None:
                    assignment_by_id[doctor_id] = row.get("assignment_status")

        for doctor in doctors:
            doctor_id = str(doctor["user_id"])
            status_record = availability_by_id.get(doctor_id)
            reported_status = availability_label(status_record)
            doctor_schedules = schedules_by_id.get(doctor_id, [])
            schedule_active = any(
                schedule_is_active(schedule, now_utc)
                for schedule in doctor_schedules
            )
            active_assignment = assignment_by_id.get(doctor_id)

            if active_assignment == "ACCEPTED":
                routing_status = "ASSIGNED"
                routing_note = "Doctor has accepted an active patient assignment."
            elif active_assignment == "REQUESTED":
                routing_status = "ASSIGNMENT_PENDING"
                routing_note = "A nurse assignment request is awaiting doctor response."
            elif reported_status != "AVAILABLE":
                routing_status = reported_status
                routing_note = (status_record or {}).get("reason") or "Doctor is not marked as currently available."
            elif schedule_active:
                routing_status = "AVAILABLE"
                routing_note = "Doctor is marked available and has an active duty schedule."
            elif doctor_schedules:
                routing_status = "OUTSIDE_SHIFT"
                routing_note = "Doctor is marked available but is outside the recorded active shift."
            else:
                routing_status = "NO_SCHEDULE"
                routing_note = "No active duty schedule is recorded."

            doctor["availability"] = {
                "status": reported_status,
                "routing_status": routing_status,
                "routing_note": routing_note,
                "schedule_active_now": schedule_active,
                "active_assignment_status": active_assignment,
                "expected_available_at": (status_record or {}).get("expected_available_at"),
                "reason": (status_record or {}).get("reason"),
                "updated_at": (status_record or {}).get("updated_at"),
            }
'''
    if old_block not in text:
        raise RuntimeError("Could not find the expected doctor-directory block in nurse_dashboard.py. No file was changed.")
    text = text.replace(old_block, new_block, 1)
    path.write_text(text, encoding="utf-8", newline="\n")
