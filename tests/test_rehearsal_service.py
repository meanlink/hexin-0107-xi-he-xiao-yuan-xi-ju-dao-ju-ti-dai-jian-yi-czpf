from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import seed
from domain.seed import NOW, SCENE
from runtime.dispatch import invoke
from runtime.errors import BusinessError
from runtime.storage import connect


class RehearsalIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.file=Path(tmp)/"rehearsal.sqlite3"
        self.seed=seed(self.file)
        self.query={"scene":SCENE,"at":NOW}
        self.change={"prop":"PLAIN-BOX","expected":2,"state":"hold"}
        self.set_id="FIRST-SET"

    def call(self,cmd,fields,role="operator",key=None):
        return invoke(cmd,fields,role,path=self.file,request_key=key)

    def prepare(self,code):
        plan=self.call("preview-stage-layout",self.query,"viewer")
        self.call("propose-stage-layout",{**self.query,"proposal":code,"stamp":plan["stamp"]})
        return plan

    def signed(self, code):
        plan=self.prepare(code)
        self.inspect(code,plan)
        return { "proposal":code,"at":NOW+20 }

    def inspect(self, code, plan):
        for position, item in plan["positions"].items():
            self.call("witness-floor-check",{
                "proposal":code,"position":position,"measurement":item["measurement"],
                "checker":"West ramp supervisor","passed":True,"at":NOW+15,"note":"Tape verified",
            })

    def test_builder_cannot_sign_lock_and_stale_cannot_reuse_key(self):
        request=self.signed(self.set_id)
        with self.assertRaises(BusinessError) as error:
            self.call("lock-scene-arrangement",request,"operator")
        self.assertEqual(error.exception.status,403)
        self.call("condition-prop",self.change)
        with self.assertRaises(BusinessError) as blocked:
            self.call("lock-scene-arrangement",request,"admin","LOCK-SAFETY")
        self.assertEqual(blocked.exception.code,"arrangement_changed")

    def test_two_concurrent_approved_layouts_do_not_reserve_same_props(self):
        proposals=[self.signed(code) for code in ("FIRST-SET","SECOND-SET")]

        def reserve(body):
            try:
                response=self.call("lock-scene-arrangement",body,"admin")
                return response["status"]
            except BusinessError as issue:
                return issue.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            returned=list(pool.map(reserve,proposals))
        self.assertEqual(sorted(returned),["arrangement_changed","locked"])
        floor=self.call("floor-plan-at",{"scene":SCENE,"at":NOW+305})
        self.assertEqual({item["prop"] for item in floor["set"]},{"PLAIN-BOX","POSTCARD"})
        self.assertEqual(len({item["proposal"] for item in floor["set"]}),1)

    def test_checklist_reports_superseded_measure_not_pass_condition(self):
        payload=self.signed(self.set_id)
        before=self.call("walkthrough-checklist",payload)
        self.assertEqual([mark["outcome"] for mark in before["checks"]],["passed","passed"])
        self.call("condition-prop",self.change)
        after=self.call("walkthrough-checklist",payload)
        self.assertEqual([mark["outcome"] for mark in after["checks"]],["superseded","passed"])

    def test_likeness_history_records_full_version_chain_after_retraction(self):
        body={"from":"PLAIN-BOX","to":"BLUE-BOX","relation":"same_silhouette","approved":False,"expected":1}
        self.call("review-likeness",body,"admin")
        report=self.call("likeness-history",body)
        self.assertEqual(report["latest"],2)
        self.assertEqual([row["approved"] for row in report["reviews"]],[1,0])
        options=self.call("reachable-prop-specs",{"prop":"BLUE-BOX","at":NOW})
        self.assertNotIn("PLAIN-BOX",{item["prop"] for item in options["options"]})

    def test_live_floor_plan_tells_stagehand_to_remove_unsafe_booked_item(self):
        payload=self.signed(self.set_id)
        self.call("lock-scene-arrangement",payload,"admin")
        self.call("condition-prop",self.change)
        running=self.call("floor-plan-at",{"scene":SCENE,"at":NOW+305})
        self.assertEqual(running["requires_removal"],["PLAIN-BOX"])
        self.assertEqual(len(running["set"]),2)
        reported=self.call("strike-scene",{"proposal":self.set_id,"at":NOW+315})
        self.assertEqual(reported["struck"],NOW+315)
        ended=self.call("floor-plan-at",{"scene":SCENE,"at":NOW+315})
        self.assertEqual(ended["set"],[])

    def test_seed_restart_does_not_revert_prop_hold_or_insert_duplicate_scene(self):
        self.call("condition-prop",self.change)
        self.assertEqual(seed(self.file),self.seed)
        current=self.call("prop-card",{"prop":"PLAIN-BOX","at":NOW},"viewer")
        self.assertEqual(current["prop"]["state"],"hold")
        db=connect(self.file)
        self.addCleanup(db.close)
        self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0],"wal")
        self.assertEqual(db.execute("SELECT count(*) FROM scene_plans").fetchone()[0],1)

    def test_failed_step_does_not_allow_repeating_dressing_ticket(self):
        plan=self.prepare(self.set_id)
        outcome=self.call("witness-floor-check",{
            "proposal":self.set_id,"position":"desk","measurement":plan["positions"]["desk"]["measurement"],
            "checker":"Ari","passed":False,"at":NOW+11,"note":"Paint appears uneven",
        })
        self.assertEqual(outcome["status"],"rejected")
        with self.assertRaisesRegex(BusinessError,"no longer pending"):
            self.call("lock-scene-arrangement",{"proposal":self.set_id,"at":NOW+21},"admin")
        self.assertEqual(self.call("floor-plan-at",{"scene":SCENE,"at":NOW+305})["set"],[])

    def test_exact_stamp_retry_does_not_duplicate_proposals(self):
        source=self.call("preview-stage-layout",self.query)
        proposal={**self.query,"proposal":self.set_id,"stamp":source["stamp"]}
        first=self.call("propose-stage-layout",proposal,key="OP-142")
        second=self.call("propose-stage-layout",proposal,key="OP-142")
        self.assertEqual(first,second)
        with self.assertRaisesRegex(BusinessError,"different body"):
            self.call("propose-stage-layout",{**proposal,"proposal":"EDIT-RETRY"},key="OP-142")
        result=self.call("walkthrough-status",{"proposal":self.set_id})
        self.assertEqual(result["checks"],[])

    def test_calendar_marks_do_not_include_already_ended_rehearsals(self):
        period={"start":NOW,"end":NOW+301}
        calendar=self.call("rehearsal-calendar",period)
        self.assertEqual([row["scene"] for row in calendar["rehearsals"]],[SCENE])
        self.assertEqual(calendar["rehearsals"][0]["positions"],2)
        self.assertEqual(self.call("rehearsal-calendar",{"start":NOW+1600,"end":NOW+1610})["rehearsals"],[])

    def test_revoked_relation_refreshes_current_walkthrough_checklist(self):
        args=self.signed(self.set_id)
        update={"from":"BLUE-BOX","to":"PLAIN-BOX","relation":"same_silhouette","expected":1,"approved":False}
        self.call("review-likeness",update,"admin")
        workshop=self.call("walkthrough-checklist",args)
        self.assertEqual(workshop["checks"][0]["outcome"],"superseded")
        self.assertEqual(workshop["checks"][1]["outcome"],"passed")
        with self.assertRaises(BusinessError) as denied:
            self.call("lock-scene-arrangement",args,"admin")
        self.assertEqual(denied.exception.code,"arrangement_changed")

    def test_staff_cannot_reclassify_visual_provenance_by_alias(self):
        normalized={"prop":"PLAIN-BOX","expected":2,"provenance":"supplier-style-override",
                    "scale":"cm","width":55,"depth":58,"height":62,"grams":2400,"measured":NOW,"observed":NOW}
        with self.assertRaisesRegex(BusinessError,"unknown"):
            self.call("measure-prop",normalized)
        form=self.call("position-candidates",self.query)
        found=form["marks"]["desk"]["choices"][0]
        self.assertEqual((found["prop"],found["measurement"]),("PLAIN-BOX",2))

    def test_signed_rehearsal_cannot_use_exact_measurement_if_it_is_put_on_hold(self):
        plan=self.prepare(self.set_id)
        before=self.call("position-candidates",self.query)
        self.assertEqual(before["marks"]["desk"]["choices"][0]["prop"],"PLAIN-BOX")
        self.call("condition-prop",self.change)
        rejected=self.call("preview-stage-layout",self.query,"viewer")
        self.assertEqual(rejected["missing"],["desk"])
        self.assertEqual(rejected["filtered"]["desk"]["not_ready"],1)
        self.assertNotEqual(plan["stamp"],rejected["stamp"])

    def test_roles_hide_shop_candidate_review_while_public_preview_remains(self):
        with self.assertRaises(BusinessError) as denied:
            self.call("pending-likeness",{"prop":"BLUE-BOX"},"viewer")
        self.assertEqual(denied.exception.status,403)
        tally=self.call("candidate-neighbourhood",{"prop":"BLUE-BOX","role":"background"},"viewer")
        self.assertIn("LARGE-BOX",{row["prop"] for row in tally["choices"]})

    def test_two_lock_requests_on_same_proposal_with_identical_key_are_idempotent(self):
        body=self.signed(self.set_id)
        first=self.call("lock-scene-arrangement",body,"admin","MATINEE-FLOOR")
        retry=self.call("lock-scene-arrangement",body,"admin","MATINEE-FLOOR")
        self.assertEqual(first,retry)
        report=self.call("walkthrough-status",body)
        self.assertEqual({entry["prop"] for entry in report["reservations"]},{"PLAIN-BOX","POSTCARD"})
        self.assertEqual(len(report["reservations"]),2)

    def test_evening_revision_invalidates_morning_proposal_before_first_witness(self):
        plan=self.prepare(self.set_id)
        reopened=self.call("revise-blocking",{"scene":SCENE,"expected":4,"max_total_g":4200,
                                              "doors_open":NOW+800,"strike_at":NOW+1700},"admin")
        self.assertEqual(reopened["revision"],5)
        self.call("sign-blocking",{"scene":SCENE,"expected":5},"admin")
        with self.assertRaises(BusinessError) as stale:
            self.inspect(self.set_id, plan)
        self.assertEqual(stale.exception.code,"arrangement_changed")

    def test_rehearsal_candidate_basis_changes_on_new_recorded_measurement(self):
        before=self.call("preview-stage-layout",self.query)
        board={"prop":"PLAIN-BOX","expected":2,"provenance":"floor-gauge","scale":"cm",
               "width":57,"depth":55,"height":65,"grams":3100,"measured":NOW,"observed":NOW}
        self.call("measure-prop",board)
        after=self.call("preview-stage-layout",self.query)
        self.assertNotEqual(before["stamp"],after["stamp"])
        self.assertEqual(after["positions"]["desk"]["measurement"],3)
        self.assertEqual(after["mass_g"],3390)

    def test_early_strike_is_refused_without_canceling_rehearsal_booking(self):
        payload=self.signed(self.set_id)
        self.call("lock-scene-arrangement",payload,"admin")
        with self.assertRaisesRegex(BusinessError,"ready to strike"):
            self.call("strike-scene",{"proposal":self.set_id,"at":NOW+299})
        future=self.call("floor-plan-at",{"scene":SCENE,"at":NOW+300})
        self.assertEqual(len(future["set"]),2)
