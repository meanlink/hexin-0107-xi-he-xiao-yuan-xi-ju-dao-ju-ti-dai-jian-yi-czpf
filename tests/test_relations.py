from domain import props, relations
from runtime.errors import BusinessError
from tests.workroom import WorkroomCase


class RelationshipTests(WorkroomCase):
    def test_handled_items_require_direct_silhouette(self):
        options=relations.graph_preview(self.conn,{"prop":"BLUE-BOX","role":"handled"})
        keys=[item["prop"] for item in options["choices"]]
        self.assertIn("PLAIN-BOX",keys)
        self.assertNotIn("LARGE-BOX",keys)

    def test_passive_background_can_follow_two_approved_substitutions(self):
        relations.amend(self.conn,{"from":"PLAIN-BOX","to":"POSTCARD","expected":0,
                                   "relation":"same_silhouette","approved":True})
        opts=relations.path_options(self.conn,"BLUE-BOX","background")
        self.assertEqual(opts["POSTCARD"][0],2)
        self.assertEqual(len(opts["POSTCARD"][1]),2)
        self.assertNotIn("POSTCARD",relations.path_options(self.conn,"BLUE-BOX","handled"))

    def test_suggested_edge_remains_pending_regardless_requested_approval(self):
        edge=relations.amend(self.conn,{"from":"PLAIN-BOX","to":"POSTCARD","expected":0,
                                       "relation":"suggested","approved":True})
        self.assertFalse(edge["approved"])
        self.assertNotIn("POSTCARD",relations.path_options(self.conn,"PLAIN-BOX","background"))
        self.assertEqual(len(relations.pending_edges(self.conn,{"prop":"POSTCARD"})["awaiting_review"]),1)

    def test_scoped_visual_family_prevents_respelling_unsafe_substitution(self):
        props.register(self.conn,{"prop":"CONE","category":"safety-foam","caption":"Foam cone","family":"worktable"})
        with self.assertRaisesRegex(BusinessError,"scoped"):
            relations.amend(self.conn,{**self.edge,"to":"CONE","expected":0})

    def test_reversed_duplicate_approval_requires_expected_current_revision(self):
        with self.assertRaisesRegex(BusinessError,"approval changed"):
            relations.amend(self.conn,{**self.edge,"from":"PLAIN-BOX","to":"BLUE-BOX","expected":0})
        confirmed=relations.amend(self.conn,{**self.edge,"from":"PLAIN-BOX","to":"BLUE-BOX"})
        self.assertEqual(confirmed["revision"],2)

    def test_revoked_edge_does_not_exit_current_neighbourhood(self):
        before=relations.path_options(self.conn,"BLUE-BOX","handled")
        self.assertIn("PLAIN-BOX",before)
        relations.amend(self.conn,self.edge)
        self.assertNotIn("PLAIN-BOX",relations.path_options(self.conn,"BLUE-BOX","handled"))

    def test_edge_revision_requires_the_exact_path_referenced_by_old_arrangement(self):
        _, trace=relations.path_options(self.conn,"BLUE-BOX","handled")["PLAIN-BOX"]
        self.assertTrue(relations.trace_valid(self.conn,trace))
        relations.amend(self.conn,{**self.edge,"approved":True})
        self.assertFalse(relations.trace_valid(self.conn,trace))
        _, retested=relations.path_options(self.conn,"BLUE-BOX","handled")["PLAIN-BOX"]
        self.assertTrue(relations.trace_valid(self.conn,retested))
        self.assertEqual(retested[-1][2],trace[-1][2]+1)
