from domain import props, relations, setup
from runtime.errors import BusinessError
from tests.workroom import WorkroomCase


class LayoutTests(WorkroomCase):
    def test_unknown_size_and_overwide_original_both_report_why(self):
        candidate=setup.preview(self.conn,self.input)
        self.assertEqual(candidate["positions"]["desk"]["prop"],"PLAIN-BOX")
        self.assertEqual(candidate["filtered"]["desk"],{"footprint":1,"unverified":1})
        self.assertEqual(candidate["mass_g"],3490)

    def test_weight_constrained_solution_keeps_card_and_marks_missing_desk(self):
        self.rehearsal(weight=2000)
        result=setup.preview(self.conn,{**self.input,"scene":"LAST-POST-ENCORE"})
        self.assertEqual(result["missing"],["desk"])
        self.assertEqual(result["positions"]["upstage"]["prop"],"POSTCARD")

    def test_incomplete_layout_cannot_issue_dressing_ticket(self):
        self.rehearsal(weight=2000)
        input={**self.input,"scene":"LAST-POST-ENCORE"}
        result=setup.preview(self.conn,input)
        with self.assertRaises(BusinessError) as err:
            setup.issue(self.conn,{**input,"proposal":"NO-DESK","stamp":result["stamp"]})
        self.assertEqual(err.exception.code,"incomplete_layout")

    def test_repainted_unverified_candidate_only_enters_after_current_floor_reading(self):
        props.measure(self.conn,{**self.measure,"prop":"STENCIL","width":55,"depth":50,"height":60,"grams":1100})
        result=setup.preview(self.conn,self.input)
        self.assertEqual(result["positions"]["desk"]["prop"],"STENCIL")
        self.assertEqual(result["positions"]["desk"]["measurement"],3)

    def test_old_proposal_stamp_fails_after_signed_likeness_change(self):
        former=setup.preview(self.conn,self.input)
        relations.amend(self.conn,{**self.edge,"approved":True})
        with self.assertRaisesRegex(BusinessError,"another arrangement"):
            setup.issue(self.conn,{**self.input,"proposal":"AFTER-EDIT","stamp":former["stamp"]})

    def test_stage_never_assigns_one_prop_to_multiple_positions(self):
        self.rehearsal()
        result=setup.preview(self.conn,{**self.input,"scene":"LAST-POST-ENCORE"})
        identities={item["prop"] for item in result["positions"].values()}
        self.assertEqual(len(identities),len(result["positions"]))
        self.assertEqual(result["missing"],[])

    def test_cross_rehearsal_conflicts_pinpoint_shared_candidates_before_lock(self):
        self.rehearsal()
        result=setup.conflicts(self.conn,{**self.input,"other_scene":"LAST-POST-ENCORE"})
        self.assertTrue(result["simultaneous"])
        self.assertIn({"position":"desk","other_position":"desk","shared":["PLAIN-BOX"]},result["candidate_conflicts"])
        self.assertIn({"position":"upstage","other_position":"upstage","shared":["POSTCARD"]},result["candidate_conflicts"])
