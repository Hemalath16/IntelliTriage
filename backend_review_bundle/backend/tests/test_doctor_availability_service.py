import unittest
from datetime import datetime, timezone

from services.doctor_availability_service import (
    availability_label,
    parse_expected_available_at,
    schedule_is_active,
)


class DoctorAvailabilityServiceTests(unittest.TestCase):
    def test_missing_status_is_not_available(self):
        self.assertEqual(availability_label(None), "STATUS_NOT_RECORDED")

    def test_known_status_is_normalized(self):
        self.assertEqual(
            availability_label({"availability_status": "available"}),
            "AVAILABLE",
        )

    def test_expected_time_requires_timezone(self):
        with self.assertRaises(ValueError):
            parse_expected_available_at("2026-12-11T12:30:00")

    def test_schedule_active_in_asia_kolkata(self):
        # 2026-12-14 is Monday. 05:00 UTC is 10:30 IST.
        schedule = {
            "day_of_week": 0,
            "start_time": "09:00:00",
            "end_time": "17:00:00",
            "timezone": "Asia/Kolkata",
            "is_active": True,
        }
        now = datetime(2026, 12, 14, 5, 0, tzinfo=timezone.utc)
        self.assertTrue(schedule_is_active(schedule, now))

    def test_schedule_inactive_outside_shift(self):
        schedule = {
            "day_of_week": 0,
            "start_time": "09:00:00",
            "end_time": "17:00:00",
            "timezone": "Asia/Kolkata",
            "is_active": True,
        }
        now = datetime(2026, 12, 14, 14, 0, tzinfo=timezone.utc)
        self.assertFalse(schedule_is_active(schedule, now))


if __name__ == "__main__":
    unittest.main()
