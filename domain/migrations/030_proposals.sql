CREATE TABLE IF NOT EXISTS set_proposals (
  proposal TEXT PRIMARY KEY,
  scene TEXT NOT NULL REFERENCES scene_plans(scene),
  revision INTEGER NOT NULL,
  issued INTEGER NOT NULL,
  stamp TEXT NOT NULL,
  measured_mass_g INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('suggested','checked','locked','rejected'))
);
CREATE TABLE IF NOT EXISTS selected_props (
  proposal TEXT NOT NULL REFERENCES set_proposals(proposal),
  position TEXT NOT NULL,
  prop TEXT NOT NULL REFERENCES props(prop),
  revision INTEGER NOT NULL,
  measurement INTEGER NOT NULL,
  in_rotation INTEGER NOT NULL,
  edge_trace TEXT NOT NULL,
  PRIMARY KEY(proposal,position),
  UNIQUE(proposal,prop)
);
