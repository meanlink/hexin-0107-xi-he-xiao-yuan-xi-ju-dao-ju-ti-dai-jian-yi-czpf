from domain import props, scenes, setup, walkthrough
from runtime.errors import BusinessError
from tests.workroom import WorkroomCase


class WalkthroughTests(WorkroomCase):
    def setUp(self):
        super().setUp()
        self.proposal=self.propose()
        self.check={"proposal":"DRESS-1","position":"desk","measurement":2,"checker":"Jo",
                    "note":"Floor tape aligns","passed":True,"at":self.now+10}
        self.lock={"proposal":"DRESS-1","at":self.now+15}

    def full_check(self):
        walkthrough.witness(self.conn,self.check)
        return walkthrough.witness(self.conn,{**self.check,"position":"upstage"})

    def test_signoff_requires_specific_measurement_edition(self):
        with self.assertRaisesRegex(BusinessError,"same physical"):
            walkthrough.witness(self.conn,{**self.check,"measurement":3})
        self.assertEqual(walkthrough.status(self.conn,self.lock)["checks"],[])

    def test_failed_spot_check_blocks_whole_arrangement(self):
        actual=walkthrough.witness(self.conn,{**self.check,"passed":False,"note":"Corner snags costume"})
        self.assertEqual(actual["status"],"rejected")
        with self.assertRaisesRegex(BusinessError,"no longer pending"):
            walkthrough.lock(self.conn,self.lock)

    def test_partial_check_cannot_lock_until_every_position_verified(self):
        walkthrough.witness(self.conn,self.check)
        with self.assertRaisesRegex(BusinessError,"full floor check"):
            walkthrough.lock(self.conn,self.lock)
        walkthrough.witness(self.conn,{**self.check,"position":"upstage"})
        self.assertEqual(walkthrough.lock(self.conn,self.lock)["booked"],2)

    def test_hold_after_check_changes_physical_arrangement(self):
        self.full_check()
        props.change_state(self.conn,{"prop":"PLAIN-BOX","expected":2,"state":"hold"})
        with self.assertRaises(BusinessError) as err:
            walkthrough.lock(self.conn,self.lock)
        self.assertEqual(err.exception.code,"arrangement_changed")

    def test_lock_keeps_second_overlapping_scene_unavailable(self):
        self.full_check()
        walkthrough.lock(self.conn,self.lock)
        self.rehearsal()
        result=setup.preview(self.conn,{**self.input,"scene":"LAST-POST-ENCORE"})
        self.assertEqual(set(result["missing"]),{"desk","upstage"})

    def test_early_strike_releases_overlap_when_rehearsal_has_started(self):
        self.full_check()
        walkthrough.lock(self.conn,self.lock)
        self.rehearsal()
        returned=walkthrough.strike(self.conn,{"proposal":"DRESS-1","at":self.now+305})
        self.assertEqual(returned["struck"],self.now+305)
        result=setup.preview(self.conn,{**self.input,"scene":"LAST-POST-ENCORE","at":self.now+306})
        self.assertEqual(result["missing"],[])

    def test_rescheduling_locked_scene_first_requires_strike(self):
        self.full_check()
        walkthrough.lock(self.conn,self.lock)
        with self.assertRaisesRegex(BusinessError,"Strike the checked set"):
            scenes.open_revision(self.conn,{"scene":self.input["scene"],"expected":4,"max_total_g":8000,
                                            "doors_open":self.now+350,"strike_at":self.now+1800})

    def test_lock_receipt_cannot_precede_last_witness(self):
        self.full_check()
        with self.assertRaisesRegex(BusinessError,"cannot precede"):
            walkthrough.lock(self.conn,{**self.lock,"at":self.now+9})
        self.assertEqual(walkthrough.status(self.conn,self.lock)["status"],"checked")

    def test_pending_window_tracks_fraction_of_checked_positions(self):
        walkthrough.witness(self.conn,self.check)
        result=walkthrough.pending_walkthroughs(self.conn,{"at":self.now,"within":300})
        self.assertEqual(result["holds"][0]["inspected"],1)
        self.assertEqual(result["holds"][0]["staged"],2)
        self.assertEqual(walkthrough.pending_walkthroughs(self.conn,{"at":self.now,"within":299})["holds"],[])
