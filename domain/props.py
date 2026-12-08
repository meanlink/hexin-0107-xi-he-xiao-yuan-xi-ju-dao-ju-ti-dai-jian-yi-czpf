"""Props and certified physical observations kept separate from handwritten cards."""
from unicodedata import normalize

from runtime.errors import BusinessError

SOURCES = {"shop-caliper", "floor-gauge", "handwritten-card", "supplier-sheet"}
CERTIFIED = {"shop-caliper", "floor-gauge"}


def text(body, name, limit=150):
    value = body.get(name)
    if not isinstance(value, str):
        raise BusinessError(f"{name} must be text", 400)
    clean = normalize("NFKC", value).strip()
    if not clean or len(clean)>limit or any(ord(ch)<32 for ch in clean):
        raise BusinessError(f"{name} is outside the prop card format", 400)
    return clean


def number(body, name, lower=1, upper=4_102_444_800):
    value = body.get(name)
    if type(value) is not int or not lower<=value<=upper:
        raise BusinessError(f"{name} is outside its approved integer range", 400)
    return value


def size(body, field):
    units = {"mm":1,"cm":10,"m":1000}
    unit = text(body,"scale",3)
    value = number(body,field,1,8000) * units.get(unit,0)
    if not 1<=value<=8000:
        raise BusinessError("Use documented metric units and a scale under eight metres", 400)
    return value


def register(conn, body, role=None):
    key,category,caption,family = (text(body,name) for name in ("prop","category","caption","family"))
    conn.execute("INSERT INTO props VALUES(?,?,?,?,1,'ready')",(key,category,caption,family))
    return {"prop":key,"revision":1,"category":category,"family":family}


def get(conn,key):
    row = conn.execute("SELECT * FROM props WHERE prop=?",(key,)).fetchone()
    if row is None:
        raise BusinessError("Prop is unknown",404)
    return row


def measure(conn, body, role=None):
    key = text(body,"prop")
    row = get(conn,key)
    expected = number(body,"expected")
    if row["revision"]!=expected or row["state"]=="withdrawn":
        raise BusinessError("Prop registry revision changed or item has been withdrawn")
    source = text(body,"provenance")
    if source not in SOURCES:
        raise BusinessError("Measurement source is unknown",400)
    checked, reported = number(body,"measured"), number(body,"observed")
    if checked>reported or reported-checked>90*86400:
        raise BusinessError("Measurement receipt is outside its verification term")
    older = conn.execute("SELECT max(measured) FROM measurements WHERE prop=? AND provenance IN ('shop-caliper','floor-gauge')",
                         (key,)).fetchone()[0]
    if source in CERTIFIED and older is not None and checked<older:
        raise BusinessError("Certified dimension cannot overwrite a newer floor reading")
    w,d,h = (size(body,name) for name in ("width","depth","height"))
    grams = number(body,"grams",1,35000)
    edition = expected+1
    conn.execute("INSERT INTO measurements VALUES(?,?,?,?,?,?,?,?,?)",
                 (key,edition,w,d,h,grams,source,checked,reported))
    conn.execute("UPDATE props SET revision=? WHERE prop=?",(edition,key))
    return {"prop":key,"edition":edition,"source":source,"certified":source in CERTIFIED,
            "dimensions_mm":[w,d,h],"grams":grams}


def change_state(conn,body,role=None):
    key,state = text(body,"prop"),text(body,"state")
    current = get(conn,key)
    if state not in {"ready","hold","withdrawn"}:
        raise BusinessError("Unknown condition",400)
    if current["state"]=="withdrawn" or current["revision"]!=number(body,"expected"):
        raise BusinessError("Cannot edit retired or superseded prop card")
    if state=="ready" and verified(conn,key,number(body,"at")) is None:
        raise BusinessError("Ready condition needs a current certified surface measurement")
    conn.execute("UPDATE props SET revision=revision+1,state=? WHERE prop=?",(state,key))
    return {"prop":key,"revision":current["revision"]+1,"state":state}


def verified(conn,key,at):
    return conn.execute(
        "SELECT * FROM measurements WHERE prop=? AND provenance IN ('shop-caliper','floor-gauge') "
        "AND measured<=? AND measured>=? AND observed<=? ORDER BY measured DESC,edition DESC LIMIT 1",
        (key,at,at-90*86400,at)
    ).fetchone()


def card(conn,body,role=None):
    key=text(body,"prop")
    at=number(body,"at")
    item=get(conn,key)
    validated=verified(conn,key,at)
    entries=conn.execute(
        "SELECT edition,provenance,measured,observed FROM measurements WHERE prop=? ORDER BY edition DESC",
        (key,)
    )
    return {"prop":dict(item),"verified":dict(validated) if validated else None,
            "receipts":[dict(entry) for entry in entries]}


def missing_specs(conn,body,role=None):
    family,at=text(body,"family"),number(body,"at")
    listed=conn.execute("SELECT prop,caption,revision FROM props WHERE family=? AND state='ready' ORDER BY prop",(family,))
    return {"family":family,"requires_floor_check":[dict(item) for item in listed if not verified(conn,item["prop"],at)]}


def discrepancies(conn,body,role=None):
    code,at=text(body,"prop"),number(body,"at")
    get(conn,code)
    baseline=verified(conn,code,at)
    if not baseline:
        return {"prop":code,"status":"requires_workshop_check","deviations":[]}
    imported=conn.execute(
        "SELECT * FROM measurements WHERE prop=? AND observed<=? AND provenance IN ('handwritten-card','supplier-sheet') "
        "ORDER BY observed DESC,edition DESC LIMIT 1", (code,at)
    ).fetchone()
    options=[]
    if imported:
        tolerances={"width_mm":20,"depth_mm":20,"height_mm":20,"grams":150}
        for field,limit in tolerances.items():
            delta=imported[field]-baseline[field]
            if abs(delta)>limit:
                options.append({"field":field,"difference":delta,"tolerance":limit})
    return {"prop":code,"status":"dimensions_conflict" if options else "verified","edition":baseline["edition"],
            "catalogue_edition":imported["edition"] if imported else None,"deviations":options}
