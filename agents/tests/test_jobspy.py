"""JobSpy adapter tests; no internet, no third-party package required."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from personal_agents.career import demo_data,run,validate_params
from personal_agents.jobspy_provider import scrape_query,validate_query,retrieve
from personal_agents.store import Store

class Frame:
    def __init__(self,rows,attrs=None):
        self.rows=rows;self.attrs=attrs or {}
    def __len__(self):return len(self.rows)
    def head(self,n):return Frame(self.rows[:n],self.attrs)
    def to_dict(self,orient):return self.rows

class JobSpyTests(unittest.TestCase):
    def setUp(self):
        self.profile,_=demo_data("2027-01-02")
        self.query={"site":"seek","country":"Australia","term":"GIS Analyst","location":"Melbourne","limit":15,"hours":72,"remote":True,"job_type":"contract"}
        self.params={"mode":"jobspy","confirmed":True,"authorize_jobspy":True,"profile":self.profile,"query":self.query}
        self.raw={"site":"seek","title":"GIS Analyst","company":"Fictional Test Employer","location":"Australia","job_url":"https://example.invalid/job/1","description":"GIS, Python and QGIS. Visa sponsorship is available.","date_posted":date(2027,1,1),"is_remote":True,"job_type":"contract","currency":"AUD","interval":"yearly","min_amount":90000.0,"max_amount":120000.0}
    def test_query_allowlist_and_consent(self):
        self.assertEqual(validate_params(self.params)["query"],self.query)
        for q in ({**self.query,"site":"https://evil.invalid"},{**self.query,"country":"USA"},{**self.query,"limit":1000},{**self.query,"remote":"yes"},{**self.query,"term":"\n"},{**self.query,"hours":True}):
            with self.assertRaises(ValueError):validate_query(q)
        with self.assertRaises(ValueError):validate_params({**self.params,"authorize_jobspy":False})
    def test_request_is_public_only_and_bounded(self):
        calls=[]
        def fake(**kw):
            calls.append(kw);return Frame([self.raw]*30,{"warnings":{"seek":["unsupported filter"]}})
        data=scrape_query(self.query,fake)
        self.assertEqual(len(data["rows"]),15)
        self.assertEqual(data["received"],30)
        self.assertTrue(data["warnings"])
        self.assertEqual(calls[0]["site_name"],["seek"])
        self.assertEqual(calls[0]["country_indeed"],"Australia")
        self.assertEqual(calls[0]["job_type"],"contract")
        self.assertFalse(calls[0]["fetch_description"])
        self.assertNotIn("proxies",calls[0])
        self.assertNotIn(self.profile["name"],json.dumps(calls))
        self.assertEqual(data["rows"][0]["posted"],"2027-01-01")
    def test_board_error_is_not_no_results(self):
        with self.assertRaises(RuntimeError):
            scrape_query(self.query,lambda **kw:Frame([],{"errors":{"seek":"blocked"}}))
    def test_report_metadata_dedup_and_no_invented_deadline(self):
        data=scrape_query(self.query,lambda **kw:Frame([self.raw,self.raw,{**self.raw,"site":"indeed"},{**self.raw,"job_url":"file:///secret"}]))
        with tempfile.TemporaryDirectory() as d:
            called=[]
            def fetch(q):called.append(q);return data
            report=run(self.params,Path(d)/"result",retrieve_jobspy=fetch,as_of="2027-01-02")
            self.assertEqual(called,[self.query])
            self.assertEqual(report["counts"]["unique"],1)
            self.assertEqual(report["sources"][0]["invalid"],2)
            result=report["jobs"][0]
            self.assertEqual(result["deadline"],"")
            self.assertEqual(result["verification"],"aggregator_lead")
            self.assertEqual(result["discovery"]["salary"]["currency"],"AUD")
            self.assertEqual(result["discovery"]["posted"],"2027-01-01")
            self.assertTrue(result["eligible_for_shortlist"])
            self.assertTrue(result["risk_flags"])
            self.assertTrue((Path(d)/"result"/"career-shortlist.csv").exists())
    def test_recurrence_limits_and_failure_pauses(self):
        with tempfile.TemporaryDirectory() as d:
            st=Store(Path(d))
            with self.assertRaises(ValueError):st.create("career_search","JobSpy",self.params,repeat_seconds=60)
            i=st.create("career_search","JobSpy",self.params,repeat_seconds=86400)
            row=st.claim()
            self.assertEqual(row["id"],i)
            st.finish(i,"failed","Source unavailable")
            self.assertEqual(len(st.list()),1)
            self.assertEqual(st.get(i)["status"],"failed")
    def test_missing_install_and_failure_do_not_create_report(self):
        with tempfile.TemporaryDirectory() as d:
            with patch("personal_agents.jobspy_provider.interpreter",return_value=Path(d)/"missing"):
                with self.assertRaisesRegex(ValueError,"not installed"):retrieve(self.query)
            out=Path(d)/"out"
            def fail(q):raise ValueError("blocked")
            with self.assertRaisesRegex(ValueError,"blocked"):run(self.params,out,retrieve_jobspy=fail)
            self.assertFalse(out.exists())

if __name__=="__main__":unittest.main()
