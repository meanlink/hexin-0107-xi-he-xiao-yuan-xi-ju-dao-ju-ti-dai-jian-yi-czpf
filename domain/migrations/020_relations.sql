CREATE TABLE IF NOT EXISTS likeness_edges (
  left_prop TEXT NOT NULL REFERENCES props(prop),
  right_prop TEXT NOT NULL REFERENCES props(prop),
  relation TEXT NOT NULL CHECK(relation IN ('same_silhouette','paint_reversible','suggested')),
  cost INTEGER NOT NULL CHECK(cost>0),
  revision INTEGER NOT NULL,
  approved INTEGER NOT NULL,
  PRIMARY KEY(left_prop,right_prop),
  CHECK(left_prop<>right_prop)
);
CREATE INDEX IF NOT EXISTS likeness_targets ON likeness_edges(right_prop);
CREATE TABLE IF NOT EXISTS likeness_reviews (
  left_prop TEXT NOT NULL,
  right_prop TEXT NOT NULL,
  revision INTEGER NOT NULL,
  requested TEXT NOT NULL,
  approved INTEGER NOT NULL,
  PRIMARY KEY(left_prop,right_prop,revision),
  FOREIGN KEY(left_prop,right_prop) REFERENCES likeness_edges(left_prop,right_prop)
);
