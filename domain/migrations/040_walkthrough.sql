CREATE TABLE IF NOT EXISTS table_checks (
  proposal TEXT NOT NULL,
  position TEXT NOT NULL,
  measured_edition INTEGER NOT NULL,
  checker TEXT NOT NULL,
  observed INTEGER NOT NULL,
  passed INTEGER NOT NULL CHECK(passed IN (0,1)),
  note TEXT NOT NULL,
  PRIMARY KEY(proposal,position),
  FOREIGN KEY(proposal,position) REFERENCES selected_props(proposal,position)
);
CREATE TABLE IF NOT EXISTS floor_bookings (
  proposal TEXT NOT NULL REFERENCES set_proposals(proposal),
  prop TEXT NOT NULL REFERENCES props(prop),
  scene TEXT NOT NULL REFERENCES scene_plans(scene),
  booked_from INTEGER NOT NULL,
  booked_to INTEGER NOT NULL,
  strike_at INTEGER,
  PRIMARY KEY(proposal,prop)
);
CREATE INDEX IF NOT EXISTS busy_prop_windows ON floor_bookings(prop,booked_from,booked_to);
