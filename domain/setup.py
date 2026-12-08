"""Assign distinct props to stage positions under matching, time and weight constraints."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json

from domain import props, relations, scenes
from runtime.errors import BusinessError


def booked(conn,key,start,end):
    return conn.execute(
        "SELECT 1 FROM floor_bookings WHERE prop=? AND booked_from<? AND booked_to>? "
        "AND (strike_at IS NULL OR strike_at>?) LIMIT 1",(key,end,start,start)
    ).fetchone() is not None


def alternatives(conn,scene,position,now):
    found=[]
    declines=Counter()
    for key,(cost,trace) in relations.path_options(conn,position["requested"],position["role"]).items():
        prop=props.get(conn,key)
        measure=props.verified(conn,key,now)
        if prop["state"]!="ready":
            declines["not_ready"]+=1
            continue
        if not measure:
            declines["unverified"]+=1
            continue
        orientation,reason=scenes.fits(position,measure)
        if reason:
            declines[reason]+=1
            continue
        if booked(conn,key,scene["doors_open"],scene["strike_at"]):
            declines["occupied"]+=1
            continue
        label={"prop":key,"revision":prop["revision"],"measurement":measure["edition"],"grams":measure["grams"],
               "rotated":orientation,"score":cost + orientation,"edge_trace":trace}
        found.append(label)
    return sorted(found,key=lambda item:(item["score"],item["grams"],item["prop"]))[:8],dict(declines)


def solve(conn,scene,now):
    if not scene["signed"] or now>=scene["strike_at"]:
        raise BusinessError("A signed, unexpired blocking plan is needed")
    positions=scenes.positions(conn,scene["scene"])
    types=[]
    seen={}
    for position in positions:
        options,declines=alternatives(conn,scene,position,now)
        types.append([None,*options])
        seen[position["position"]]=declines
    choices=[]
    for combo in product(*types):
        work=tuple((position["position"],choice) for position,choice in zip(positions,combo) if choice)
        distinct={item["prop"] for _,item in work}
        weight=sum(item["grams"] for _,item in work)
        if len(distinct)!=len(work) or weight>scene["max_total_g"]:
            continue
        total=sum(item["score"] for _,item in work)
        weight_cost=(-len(work),total,weight,tuple((pos,item["prop"]) for pos,item in work))
        choices.append((weight_cost,work))
    _,work=min(choices,key=lambda item:item[0])
    selected={pos:item for pos,item in work}
    missing=[row["position"] for row in positions if row["position"] not in selected]
    stamp=sha256(json.dumps([scene["scene"],scene["revision"],sorted(selected.items())],
                            sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return {"scene":scene["scene"],"revision":scene["revision"],"positions":selected,
            "missing":missing,"filtered":seen,"stamp":stamp,"mass_g":sum(item["grams"] for item in selected.values())}


def preview(conn,body,role=None):
    scene=scenes.get(conn,props.text(body,"scene"))
    return solve(conn,scene,props.number(body,"at"))


def issue(conn,body,role=None):
    proposal=props.text(body,"proposal")
    now=props.number(body,"at")
    result=preview(conn,body)
    if result["missing"]:
        raise BusinessError("Floor plan still has unmatched blocking positions",code="incomplete_layout")
    if props.text(body,"stamp",64)!=result["stamp"]:
        raise BusinessError("Proposal was prepared against another arrangement")
    conn.execute("INSERT INTO set_proposals VALUES(?,?,?,?,?,?,'suggested')",
                 (proposal,result["scene"],result["revision"],now,result["stamp"],result["mass_g"]))
    conn.executemany("INSERT INTO selected_props VALUES(?,?,?,?,?,?,?)",
                     [(proposal,pos,item["prop"],item["revision"],item["measurement"],item["rotated"],
                       json.dumps(item["edge_trace"])) for pos,item in result["positions"].items()])
    return {"proposal":proposal,"scene":result["scene"],"status":"suggested","positions":len(result["positions"])}


def describe(conn,body,role=None):
    key=props.text(body,"proposal")
    row=conn.execute("SELECT * FROM set_proposals WHERE proposal=?",(key,)).fetchone()
    if row is None:
        raise BusinessError("No suggestion has that number",404)
    slots=conn.execute("SELECT * FROM selected_props WHERE proposal=? ORDER BY position",(key,)).fetchall()
    return {"proposal":dict(row),"items":[{**dict(item),"edge_trace":json.loads(item["edge_trace"])} for item in slots]}


def choice_matrix(conn,body,role=None):
    scene=scenes.get(conn,props.text(body,"scene"))
    moment=props.number(body,"at")
    if not scene["signed"] or moment>=scene["strike_at"]:
        raise BusinessError("A signed, unexpired blocking plan is needed")
    marks={}
    for row in scenes.positions(conn,scene["scene"]):
        options,degraded=alternatives(conn,scene,row,moment)
        marks[row["position"]]={"requested":row["requested"],"profile":row["role"],"choices":options,
                                "filtered":degraded}
    return {"scene":scene["scene"],"revision":scene["revision"],"budget_g":scene["max_total_g"],"marks":marks}


def conflicts(conn,body,role=None):
    code=props.text(body,"scene")
    other=props.text(body,"other_scene")
    if code==other:
        raise BusinessError("Compare two different rehearsals",400)
    first=choice_matrix(conn,body)
    second=choice_matrix(conn,{**body,"scene":other})
    common=[]
    for first_mark,left in first["marks"].items():
        for second_mark,right in second["marks"].items():
            overlap={x["prop"] for x in left["choices"]}&{x["prop"] for x in right["choices"]}
            if overlap:
                common.append({"position":first_mark,"other_position":second_mark,"shared":sorted(overlap)})
    a,b=scenes.get(conn,code),scenes.get(conn,other)
    overlaps=a["doors_open"]<b["strike_at"] and b["doors_open"]<a["strike_at"]
    return {"scene":code,"other_scene":other,"simultaneous":overlaps,"candidate_conflicts":common}
