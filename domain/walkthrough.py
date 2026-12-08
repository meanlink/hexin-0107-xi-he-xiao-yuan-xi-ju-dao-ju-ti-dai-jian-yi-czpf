"""Record individual floor checks and lock shared theatre assets transactionally."""
from domain import props, relations, scenes, setup
from runtime.errors import BusinessError


def current(conn,code,now):
    arrangement=setup.describe(conn,{"proposal":code})
    plan=arrangement["proposal"]
    if plan["status"] not in {"suggested","checked"} or now<plan["issued"]:
        raise BusinessError("Proposal is no longer pending walkthrough")
    scene=scenes.get(conn,plan["scene"])
    result=setup.solve(conn,scene,now)
    if result["stamp"]!=plan["stamp"] or result["missing"]:
        raise BusinessError("Prop dimensions, blocking plan or occupancy changed",code="arrangement_changed")
    return plan,scene,arrangement["items"]


def witness(conn,body,role=None):
    key,position=props.text(body,"proposal"),props.text(body,"position")
    now=props.number(body,"at")
    plan,_,arrangement=current(conn,key,now)
    selected=next((row for row in arrangement if row["position"]==position),None)
    if not selected:
        raise BusinessError("Position is outside the proposal",404)
    measured=props.number(body,"measurement")
    if measured!=selected["measurement"]:
        raise BusinessError("Witness must examine the same physical measurement edition")
    checked=props.text(body,"checker")
    note=props.text(body,"note",260)
    passed=body.get("passed")
    if type(passed) is not bool:
        raise BusinessError("Walkthrough status must be boolean",400)
    conn.execute("INSERT INTO table_checks VALUES(?,?,?,?,?,?,?)",
                 (key,position,measured,checked,now,passed,note))
    count=conn.execute("SELECT count(*) FROM table_checks WHERE proposal=? AND passed=1",(key,)).fetchone()[0]
    phase="rejected" if not passed else "checked" if count==len(arrangement) else plan["status"]
    conn.execute("UPDATE set_proposals SET status=? WHERE proposal=?",(phase,key))
    return {"proposal":key,"position":position,"status":phase,"passed":passed,"passed_positions":count}


def lock(conn,body,role=None):
    key=props.text(body,"proposal")
    now=props.number(body,"at")
    plan,scene,arrangement=current(conn,key,now)
    if plan["status"]!="checked" or now>=scene["doors_open"]:
        raise BusinessError("Both the full floor check and lock-before-doors are required")
    latest=conn.execute("SELECT max(observed) FROM table_checks WHERE proposal=?",(key,)).fetchone()[0]
    if latest is None or now<latest:
        raise BusinessError("Lock time cannot precede the physical walkthrough")
    conn.executemany("INSERT INTO floor_bookings VALUES(?,?,?,?,?,NULL)",
                     [(key,item["prop"],scene["scene"],scene["doors_open"],scene["strike_at"]) for item in arrangement])
    conn.execute("UPDATE set_proposals SET status='locked' WHERE proposal=?",(key,))
    return {"scene":scene["scene"],"proposal":key,"booked":len(arrangement),"until":scene["strike_at"],"status":"locked"}


def strike(conn,body,role=None):
    key=props.text(body,"proposal")
    moment=props.number(body,"at")
    booking=setup.describe(conn,{"proposal":key})["proposal"]
    floor=conn.execute("SELECT min(booked_from),max(strike_at) FROM floor_bookings WHERE proposal=?",(key,)).fetchone()
    if booking["status"]!="locked" or floor[0] is None or moment<floor[0]:
        raise BusinessError("The scene has no floor booking ready to strike")
    if floor[1] is not None:
        return {"proposal":key,"struck":floor[1]}
    conn.execute("UPDATE floor_bookings SET strike_at=? WHERE proposal=?",(moment,key))
    return {"proposal":key,"struck":moment}


def status(conn,body,role=None):
    key=props.text(body,"proposal")
    plan=setup.describe(conn,{"proposal":key})["proposal"]
    checks=conn.execute("SELECT * FROM table_checks WHERE proposal=? ORDER BY position",(key,))
    reservations=conn.execute("SELECT * FROM floor_bookings WHERE proposal=? ORDER BY prop",(key,))
    return {"proposal":key,"status":plan["status"],"checks":[dict(row) for row in checks],
            "reservations":[dict(row) for row in reservations]}


def checklist(conn,body,role=None):
    room=setup.describe(conn,body)
    key=room["proposal"]["proposal"]
    at=props.number(body,"at")
    marks={row["position"]:row for row in conn.execute("SELECT * FROM table_checks WHERE proposal=?",(key,))}
    reviewed=[]
    for line in room["items"]:
        verified=props.verified(conn,line["prop"],at)
        state=props.get(conn,line["prop"])
        note=marks.get(line["position"])
        valid=(verified and verified["edition"]==line["measurement"] and state["revision"]==line["revision"]
               and state["state"]=="ready")
        valid=valid and relations.trace_valid(conn,line["edge_trace"])
        outcome="superseded" if not valid else "unchecked" if not note else "passed" if note["passed"] else "failed"
        reviewed.append({"position":line["position"],"prop":line["prop"],"outcome":outcome,
                         "measurement":line["measurement"],"reviewed":note["observed"] if note else None})
    return {"proposal":key,"state":room["proposal"]["status"],"checks":reviewed}


def floor_plan(conn,body,role=None):
    key=props.text(body,"scene")
    at=props.number(body,"at")
    plan=scenes.get(conn,key)
    reserved=conn.execute(
        "SELECT f.*,p.state,p.revision FROM floor_bookings f JOIN props p USING(prop) "
        "WHERE scene=? AND booked_from<=? AND booked_to>? AND (strike_at IS NULL OR strike_at>?) "
        "ORDER BY prop", (key,at,at,at)
    )
    cards=[dict(row) for row in reserved]
    absent=[row["prop"] for row in cards if row["state"]!="ready"]
    return {"scene":key,"revision":plan["revision"],"as_of":at,"set":cards,"requires_removal":absent}


def pending_walkthroughs(conn,body,role=None):
    now=props.number(body,"at")
    end=now+props.number(body,"within",1,86400)
    room=conn.execute(
        "SELECT p.proposal,p.scene,s.doors_open,p.status,count(c.position) AS inspected,count(m.position) AS staged "
        "FROM set_proposals p JOIN scene_plans s ON s.scene=p.scene "
        "JOIN selected_props m ON m.proposal=p.proposal "
        "LEFT JOIN table_checks c ON c.proposal=m.proposal AND c.position=m.position "
        "WHERE s.doors_open>? AND s.doors_open<=? AND p.status IN ('suggested','checked') "
        "GROUP BY p.proposal ORDER BY s.doors_open,p.proposal",(now,end)
    )
    return {"from":now,"through":end,"holds":[dict(row) for row in room]}
