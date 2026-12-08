"""Prepare a theatre desk in an isolated database."""
import unittest

from domain import scenes, seed, setup
from runtime.storage import connect


class WorkroomCase(unittest.TestCase):
    def setUp(self):
        self.conn=connect(":memory:")
        self.addCleanup(self.conn.close)
        seed.seed(self.conn)
        self.now=seed.NOW
        self.input={"scene":seed.SCENE,"at":self.now}
        self.measure={"prop":"PLAIN-BOX","scale":"cm","width":60,"depth":55,"height":65,
                      "grams":3100,"provenance":"floor-gauge","expected":2,"measured":self.now,
                      "observed":self.now}
        self.edge={"from":"BLUE-BOX","to":"PLAIN-BOX","expected":1,"relation":"same_silhouette","approved":False}

    def propose(self,key="DRESS-1"):
        report=setup.preview(self.conn,self.input)
        setup.issue(self.conn,{**self.input,"stamp":report["stamp"],"proposal":key})
        return report

    def rehearsal(self,code="LAST-POST-ENCORE",weight=5000):
        row=scenes.reserve_scene(self.conn,{"scene":code,"act":"Tuesday encore","max_total_g":weight,
                                          "doors_open":self.now+310,"strike_at":self.now+1400})
        for i,key in enumerate(("desk","upstage"),start=1):
            scene=scenes.place(self.conn,{"scene":code,"position":key,"expected":i,"unit":"cm","scale":"cm",
                                         "requested":"BLUE-BOX" if i==1 else "POSTCARD",
                                         "role":"handled" if i==1 else "background",
                                         "anchor":"both","width":65,"depth":65,"height":100})
        return scenes.sign(self.conn,{"scene":code,"expected":scene["revision"]}) if row else None
