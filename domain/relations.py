"""A small reviewed neighbourhood for substitution, with versioned edge evidence."""
from heapq import heappop, heappush

from domain import props
from runtime.errors import BusinessError

COST = {"same_silhouette":1,"paint_reversible":3,"suggested":8}


def amend(conn,body,role=None):
    left=props.get(conn,props.text(body,"from"))
    right=props.get(conn,props.text(body,"to"))
    relation=props.text(body,"relation")
    if relation not in COST or left["prop"]==right["prop"]:
        raise BusinessError("A likeness edge must connect two distinct approved prop cards",400)
    if left["category"]!=right["category"] or left["family"]!=right["family"]:
        raise BusinessError("Substitution is scoped to visual class and stage family")
    if relation=="suggested":
        permitted=False
    else:
        permitted=body.get("approved")
        if type(permitted) is not bool:
            raise BusinessError("Approved must be boolean",400)
    a,b=sorted((left["prop"],right["prop"]))
    old=conn.execute("SELECT revision FROM likeness_edges WHERE left_prop=? AND right_prop=?",(a,b)).fetchone()
    expected=props.number(body,"expected",0)
    if expected!=(old["revision"] if old else 0):
        raise BusinessError("Likeness approval changed")
    conn.execute(
        "INSERT INTO likeness_edges VALUES(?,?,?,?,?,?) ON CONFLICT(left_prop,right_prop) DO UPDATE SET "
        "relation=excluded.relation,cost=excluded.cost,revision=excluded.revision,approved=excluded.approved",
        (a,b,relation,COST[relation],expected+1,permitted)
    )
    conn.execute("INSERT INTO likeness_reviews VALUES(?,?,?,?,?)",(a,b,expected+1,relation,permitted))
    return {"from":a,"to":b,"revision":expected+1,"approved":permitted,"cost":COST[relation]}


def edges(conn,key):
    return conn.execute(
        "SELECT * FROM likeness_edges WHERE (left_prop=? OR right_prop=?) AND approved=1 ORDER BY left_prop,right_prop",
        (key,key)
    ).fetchall()


def path_options(conn,root,role):
    depth_limit=1 if role=="handled" else 2
    heap=[(0,root,(),())]
    best={}
    expanded={}
    while heap:
        cost,current,trail,visited=heappop(heap)
        state=(current,len(trail))
        if state in expanded and expanded[state]<=cost:
            continue
        expanded[state]=cost
        if current not in best:
            best[current]=(cost,trail)
        if len(trail)>=depth_limit:
            continue
        for item in edges(conn,current):
            next_key=item["left_prop"] if item["right_prop"]==current else item["right_prop"]
            if next_key==root or next_key in visited:
                continue
            if role=="handled" and item["relation"]!="same_silhouette":
                continue
            edge=(item["left_prop"],item["right_prop"],item["revision"])
            heappush(heap,(cost+item["cost"],next_key,(*trail,edge),(*visited,current)))
    return best


def graph_preview(conn,body,role=None):
    key=props.text(body,"prop")
    props.get(conn,key)
    context=props.text(body,"role")
    if context not in {"handled","foreground","background"}:
        raise BusinessError("Use a supported stage position role",400)
    result=path_options(conn,key,context)
    return {"prop":key,"role":context,
            "choices":[{"prop":name,"cost":cost,"lineage":trail}
                       for name,(cost,trail) in sorted(result.items(),key=lambda pair:(pair[1][0],pair[0]))]}


def pending_edges(conn,body,role=None):
    key=props.text(body,"prop")
    props.get(conn,key)
    records=conn.execute(
        "SELECT left_prop,right_prop,relation,revision FROM likeness_edges "
        "WHERE approved=0 AND (left_prop=? OR right_prop=?) ORDER BY left_prop,right_prop",(key,key)
    )
    return {"prop":key,"awaiting_review":[dict(item) for item in records]}


def review_history(conn,body,role=None):
    start,end=sorted((props.text(body,"from"),props.text(body,"to")))
    rows=conn.execute(
        "SELECT revision,requested,approved FROM likeness_reviews WHERE left_prop=? AND right_prop=? ORDER BY revision",
        (start,end)
    ).fetchall()
    if not rows:
        raise BusinessError("Likeness approval has no history",404)
    return {"from":start,"to":end,"latest":rows[-1]["revision"],"reviews":[dict(row) for row in rows]}


def reachable_specs(conn,body,role=None):
    root=props.text(body,"prop")
    want=props.get(conn,root)
    at=props.number(body,"at")
    keys=path_options(conn,root,"foreground")
    result=[]
    for key,(cost,_) in sorted(keys.items(),key=lambda node:(node[1][0],node[0])):
        item=props.get(conn,key)
        measure=props.verified(conn,key,at)
        result.append({"prop":key,"cost":cost,"family":want["family"],"ready":item["state"]=="ready",
                       "known_size":bool(measure),"checked_at":measure["measured"] if measure else None})
    return {"from":root,"at":at,"options":result}


def trace_valid(conn,path):
    for start,end,revision in path:
        row=conn.execute(
            "SELECT revision,approved FROM likeness_edges WHERE left_prop=? AND right_prop=?",(start,end)
        ).fetchone()
        if row is None or not row["approved"] or row["revision"]!=revision:
            return False
    return True
