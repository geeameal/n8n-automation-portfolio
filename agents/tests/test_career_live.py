"""Automated tests: synthetic inputs and persisted recurrence; no real network."""
import tempfile, unittest
from pathlib import Path
from personal_agents.career import demo_data, job, risk_flags, source_catalog, validate_params
from personal_agents.store import Store

class LiveCareerTests(unittest.TestCase):
    def setUp(self):
        self.profile, _ = demo_data("2026-12-31")
        self.sources = source_catalog()["boards"]
        self.params = {"mode":"boards","confirmed":True,"authorize_boards":True,
                       "profile":self.profile,"boards":self.sources}
    def test_sources_and_manual_social(self):
        self.assertEqual(len(validate_params(self.params)["boards"]),6)
        raw={"title":"GIS Officer","company":"Synthetic employer","url":"https://www.facebook.com/posts/123",
             "description":"QGIS Python. Registration fee. Guaranteed visa. OTP."}
        j=job(raw)
        self.assertEqual(j["verification"],"unverified_social_lead")
        self.assertEqual(set(j["skills"]),{"GIS","QGIS","Python"})
        self.assertEqual(len(risk_flags(j["description"],j["source"])),4)
        self.assertEqual(validate_params({"mode":"manual","confirmed":True,"profile":self.profile,"jobs":[raw]})["jobs"][0]["source"],"facebook:manual")
    def test_recurrence_and_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            st=Store(Path(d))
            with self.assertRaises(ValueError): st.create("career_search","Demo",{"mode":"demo","confirmed":True},repeat_seconds=86400)
            with self.assertRaises(ValueError): st.create("career_search","Boards",self.params,repeat_seconds=3600)
            a=st.create("career_search","Daily",self.params,repeat_seconds=86400)
            self.assertEqual(st.claim()["id"],a)
            st.finish(a,"completed")
            child=next(t for t in st.list() if t["parent_id"]==a)
            self.assertEqual(child["status"],"queued")
            self.assertEqual(child["repeat_seconds"],86400)
            reopened=Store(Path(d));reopened.stop_recurrence(child["id"])
            self.assertEqual(reopened.get(child["id"])["status"],"cancelled")
            b=reopened.create("career_search","Daily",self.params,repeat_seconds=86400)
            self.assertEqual(reopened.claim()["id"],b)
            reopened.stop_recurrence(b);reopened.finish(b,"completed")
            self.assertFalse(any(r["parent_id"]==b for r in reopened.list()))
    def test_seen_persists(self):
        with tempfile.TemporaryDirectory() as d:
            st=Store(Path(d))
            self.assertEqual(st.mark_career_seen(["a","a","b"]),["a","b"])
            self.assertEqual(Store(Path(d)).mark_career_seen(["a","c"]),["c"])

if __name__=="__main__":unittest.main()
