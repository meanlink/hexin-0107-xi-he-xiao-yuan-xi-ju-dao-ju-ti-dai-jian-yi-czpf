from domain import props, scenes
from runtime.errors import BusinessError
from tests.workroom import WorkroomCase


class SceneTests(WorkroomCase):
    def test_strike_later_than_half_day_not_accepted_for_rehearsal(self):
        with self.assertRaisesRegex(BusinessError,"12-hour"):
            scenes.reserve_scene(self.conn,{"scene":"LATE","act":"Station interval","doors_open":self.now,
                                           "strike_at":self.now+12*3600+1,"max_total_g":5000})

    def test_signed_stage_marks_reject_changes_until_revision_opens(self):
        fields={"scene":self.input["scene"],"position":"desk","requested":"POSTCARD",
                "scale":"cm","width":65,"depth":65,"height":100,"anchor":"both","role":"handled"}
        with self.assertRaisesRegex(BusinessError,"unsigned"):
            scenes.place(self.conn,{**fields,"expected":4})
        scenes.open_revision(self.conn,{"scene":self.input["scene"],"expected":4,
                                        "doors_open":self.now+400,"strike_at":self.now+1400,"max_total_g":5000})
        self.assertEqual(scenes.place(self.conn,{**fields,"expected":5})["revision"],6)

    def test_rotation_permitted_only_for_both_anchor(self):
        measure=props.verified(self.conn,"PLAIN-BOX",self.now)
        pos={"width_mm":580,"depth_mm":610,"height_mm":660,"anchor":"both"}
        self.assertEqual(scenes.fits(pos,measure),(True,None))
        self.assertEqual(scenes.fits({**pos,"anchor":"fixed"},measure),(None,"footprint"))

    def test_height_separate_from_plan_rotation(self):
        measure=props.verified(self.conn,"PLAIN-BOX",self.now)
        pos={"width_mm":630,"depth_mm":610,"height_mm":600,"anchor":"both"}
        self.assertEqual(scenes.fits(pos,measure),(None,"height"))

    def test_empty_scene_cannot_sign(self):
        scenes.reserve_scene(self.conn,{"scene":"EMPTY","act":"No scenic table","doors_open":self.now+20,
                                        "strike_at":self.now+500,"max_total_g":7000})
        with self.assertRaisesRegex(BusinessError,"at least one"):
            scenes.sign(self.conn,{"scene":"EMPTY","expected":1})

    def test_read_story_returns_signed_revision_with_two_distinct_marks(self):
        story=scenes.story(self.conn,{"scene":self.input["scene"]})
        self.assertTrue(story["scene"]["signed"])
        self.assertEqual(story["scene"]["revision"],4)
        self.assertEqual([row["position"] for row in story["positions"]],["desk","upstage"])
