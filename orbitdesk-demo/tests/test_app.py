import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app

class DemoTest(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db"); os.close(fd)
    def tearDown(self): os.unlink(self.db)
    def lead(self, business="Acme Dental", phone="(905) 555-0100"):
        return app.create_lead({"name": "Sam", "business_name": business,
            "email": "sam@example.com", "phone": phone, "consent": True}, self.db)
    def test_phone_normalization(self):
        self.assertEqual(app.normalize_phone("(905) 555-0100"), "+19055550100")
        self.assertEqual(app.normalize_phone("1-905-555-0100"), "+19055550100")
        self.assertEqual(app.normalize_phone("+44 20 7946 0958"), "+442079460958")
        with self.assertRaises(ValueError): app.normalize_phone("123")
    def test_latest_lead_wins_no_expiry(self):
        self.lead("Old Name"); self.lead("New Name")
        resp = app.assistant_request_response(
            {"message": {"call": {"customer": {"number": "+19055550100"}}}}, self.db)
        v = resp["assistantOverrides"]["variableValues"]
        self.assertEqual(v["business_name"], "New Name"); self.assertEqual(v["is_personalized"], "true")
    def test_generic_fallback(self):
        resp = app.assistant_request_response(
            {"message": {"call": {"customer": {"number": "+14165550199"}}}}, self.db)
        v = resp["assistantOverrides"]["variableValues"]
        self.assertEqual(v["is_personalized"], "false"); self.assertEqual(v["lead_id"], "")
    def test_dummy_booking(self):
        avail = app.check_availability({"date": "2026-12-14"}, self.db)  # Monday
        self.assertTrue(avail["available_slots"])
        slot = avail["available_slots"][0]["starts_at"]
        booked = app.book_demo({"starts_at": slot, "service": "Cleaning"}, self.db)
        self.assertEqual(booked["status"], "demo_booked")
        with self.assertRaises(ValueError): app.book_demo({"starts_at": slot}, self.db)
        remaining = [s["starts_at"] for s in app.check_availability({"date": "2026-12-14"}, self.db)["available_slots"]]
        self.assertNotIn(slot, remaining)
    def test_dummy_booking_date_time_fallback(self):
        booked = app.book_demo({"date": "2026-12-14", "time": "2:00 PM",
                                "name": "Sam", "phone": "9055550100"}, self.db)
        self.assertEqual(booked["status"], "demo_booked")
        self.assertIn("2026-12-14T14:00:00", booked["starts_at"])
    def test_end_of_call_and_dashboard_filter(self):
        lead = self.lead()
        out = app.store_end_of_call({"message": {"call": {"customer": {"number": "+19055550100"}},
            "summary": "Booked demo", "transcript": "hello"}}, self.db)
        self.assertEqual(out["lead_id"], lead["id"])
        leads = app.list_leads(source=app.SOURCE, path=self.db)
        self.assertEqual(leads[0]["call_count"], 1)

if __name__ == "__main__":
    unittest.main()
