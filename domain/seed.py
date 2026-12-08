"""A spring campus play rehearses a post-office scene."""
from domain import props, relations, scenes, setup, walkthrough

NOW=2_016_000_000
SCENE="LAST-POST"
OBJECTS=(
    ("BLUE-BOX","Swan’s tall mailbox",70,80,800,"shop-caliper"),
    ("PLAIN-BOX","Workshop short blue box",60,58,650,"floor-gauge"),
    ("STENCIL","Repainted pale green model",55,50,600,"supplier-sheet"),
    ("POSTCARD","Oversized folded card",40,30,680,"shop-caliper"),
    ("LARGE-BOX","Wide floor set dressing",100,40,410,"floor-gauge"),
)


def seed(conn):
    if conn.execute("SELECT 1 FROM scene_plans WHERE scene=?",(SCENE,)).fetchone():
        return {"scene":SCENE,"now":NOW}
    for key,caption,w,d,h,source in OBJECTS:
        props.register(conn,{"prop":key,"caption":caption,"category":"postal-box","family":"post-desk"})
        props.measure(conn,{"prop":key,"scale":"mm","width":w*10,"depth":d*10,"height":h,
                           "measured":NOW-700,"observed":NOW-600,"grams":3200 if key!="POSTCARD" else 290,
                           "expected":1,"provenance":source})
    for substitute,relation in (
        ("PLAIN-BOX","same_silhouette"),("STENCIL","same_silhouette"),("LARGE-BOX","paint_reversible"),
    ):
        relations.amend(conn,{"from":"BLUE-BOX","to":substitute,"relation":relation,"expected":0,"approved":True})
    scenes.reserve_scene(conn,{"scene":SCENE,"act":"Closing time","doors_open":NOW+300,
                              "strike_at":NOW+1600,"max_total_g":5000})
    for index,position,request,role_name,w,d in (
        (1,"desk","BLUE-BOX","handled",65,65),(2,"upstage","POSTCARD","background",60,45),
    ):
        scenes.place(conn,{"scene":SCENE,"position":position,"requested":request,"role":role_name,
                          "width":w,"depth":d,"height":100,"scale":"cm","anchor":"both","expected":index})
    scenes.sign(conn,{"scene":SCENE,"expected":3})
    return {"scene":SCENE,"now":NOW}


def demo(conn):
    body={"scene":SCENE,"at":NOW}
    proposal=setup.preview(conn,body)
    setup.issue(conn,{**body,"proposal":"SUNDAY-SET","stamp":proposal["stamp"]})
    for position,item in proposal["positions"].items():
        walkthrough.witness(conn,{"proposal":"SUNDAY-SET","position":position,"measurement":item["measurement"],
                                 "checker":"matinee lead","note":"Physical item fits marked floor boundary",
                                 "passed":True,"at":NOW+10})
    booked=walkthrough.lock(conn,{"proposal":"SUNDAY-SET","at":NOW+20})
    return {"candidates":proposal,"booked":booked,"floor":walkthrough.status(conn,{"proposal":"SUNDAY-SET"})}
