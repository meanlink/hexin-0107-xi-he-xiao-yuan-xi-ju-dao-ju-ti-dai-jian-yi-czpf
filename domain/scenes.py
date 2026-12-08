"""Rehearsal windows and measurable blocking for minimum-footprint substitutes."""
from domain import props
from runtime.errors import BusinessError

MAX_POSITIONS=5


def get(conn,key):
    row=conn.execute("SELECT * FROM scene_plans WHERE scene=?",(key,)).fetchone()
    if row is None:
        raise BusinessError("Scene plan is unknown",404)
    return row


def reserve_scene(conn,body,role=None):
    key,act=props.text(body,"scene"),props.text(body,"act")
    start,end=props.number(body,"doors_open"),props.number(body,"strike_at")
    if not start<end<=start+12*3600:
        raise BusinessError("Scene booking cannot extend past a 12-hour rehearsal")
    weight=props.number(body,"max_total_g",500,45000)
    conn.execute("INSERT INTO scene_plans VALUES(?,?,1,?,?,?,0)",(key,act,start,end,weight))
    return {"scene":key,"revision":1,"strike_at":end}


def place(conn,body,role=None):
    key=props.text(body,"scene")
    row=get(conn,key)
    if row["signed"] or row["revision"]!=props.number(body,"expected"):
        raise BusinessError("Position edits require exact current unsigned blocking")
    position=props.text(body,"position")
    piece=props.get(conn,props.text(body,"requested"))
    count,has=conn.execute("SELECT count(*),count(CASE WHEN position=? THEN 1 END) FROM positions WHERE scene=?",
                           (position,key)).fetchone()
    if count>=MAX_POSITIONS and not has:
        raise BusinessError("At most five registered on-stage positions")
    role_name=props.text(body,"role")
    anchor=props.text(body,"anchor")
    if role_name not in {"background","foreground","handled"} or anchor not in {"right","both","fixed"}:
        raise BusinessError("Unknown stage position role or orientation",400)
    w,d,h=(props.size(body,name) for name in ("width","depth","height"))
    conn.execute(
        "INSERT INTO positions VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(scene,position) DO UPDATE SET "
        "requested=excluded.requested,role=excluded.role,width_mm=excluded.width_mm,depth_mm=excluded.depth_mm,"
        "height_mm=excluded.height_mm,anchor=excluded.anchor",
        (key,position,piece["prop"],role_name,w,d,h,anchor)
    )
    conn.execute("UPDATE scene_plans SET revision=revision+1 WHERE scene=?",(key,))
    return {"scene":key,"revision":row["revision"]+1,"position":position}


def positions(conn,code):
    return conn.execute("SELECT * FROM positions WHERE scene=? ORDER BY position",(code,)).fetchall()


def sign(conn,body,role=None):
    key=props.text(body,"scene")
    row=get(conn,key)
    if row["signed"] or row["revision"]!=props.number(body,"expected"):
        raise BusinessError("Blocking is already signed or changed")
    targets=positions(conn,key)
    if not targets:
        raise BusinessError("A scene needs at least one blocking position")
    if (len({item["requested"] for item in targets})!=len(targets)
            and len({item["role"] for item in targets})==1):
        raise BusinessError("A repeated anchor requires distinct roles so that substitutions can differ")
    conn.execute("UPDATE scene_plans SET signed=1,revision=revision+1 WHERE scene=?",(key,))
    return {"scene":key,"signed":True,"revision":row["revision"]+1}


def open_revision(conn,body,role=None):
    key=props.text(body,"scene")
    row=get(conn,key)
    if not row["signed"] or row["revision"]!=props.number(body,"expected"):
        raise BusinessError("Exact signed blocking revision required")
    new_weight=props.number(body,"max_total_g",500,45000)
    start,end=props.number(body,"doors_open"),props.number(body,"strike_at")
    if not start<end<=start+12*3600:
        raise BusinessError("Scene booking cannot extend past a 12-hour rehearsal")
    locked=conn.execute("SELECT 1 FROM floor_bookings WHERE scene=? AND strike_at IS NULL",(key,)).fetchone()
    if locked:
        raise BusinessError("Strike the checked set before revising locked scene blocking")
    conn.execute(
        "UPDATE scene_plans SET signed=0,revision=revision+1,doors_open=?,strike_at=?,max_total_g=? WHERE scene=?",
        (start,end,new_weight,key)
    )
    return {"scene":key,"revision":row["revision"]+1,"signed":False}


def fits(position,observation):
    if observation["height_mm"]>position["height_mm"]:
        return None,"height"
    def inside(width,depth):
        return width<=position["width_mm"] and depth<=position["depth_mm"]
    if inside(observation["width_mm"],observation["depth_mm"]):
        return False,None
    if position["anchor"]=="both" and inside(observation["depth_mm"],observation["width_mm"]):
        return True,None
    return None,"footprint"


def story(conn,body,role=None):
    key=props.text(body,"scene")
    return {"scene":dict(get(conn,key)),"positions":[dict(item) for item in positions(conn,key)]}


def upcoming(conn,body,role=None):
    start=props.number(body,"start")
    end=props.number(body,"end")
    if end<=start or end-start>7*86400:
        raise BusinessError("Plan search uses at most seven days",400)
    revisions=conn.execute(
        "SELECT s.*,count(p.position) AS marks FROM scene_plans s LEFT JOIN positions p USING(scene) "
        "WHERE doors_open<? AND strike_at>? GROUP BY s.scene ORDER BY doors_open,s.scene",(end,start)
    ).fetchall()
    calendars=[]
    for row in revisions:
        claimed=conn.execute(
            "SELECT count(*) FROM floor_bookings WHERE scene=? AND strike_at IS NULL",(row["scene"],)
        ).fetchone()[0]
        calendars.append({"scene":row["scene"],"act":row["act"],"revision":row["revision"],"positions":row["marks"],
                          "signed":bool(row["signed"]),"window":[row["doors_open"],row["strike_at"]],
                          "booked_props":claimed})
    return {"period":[start,end],"rehearsals":calendars}
