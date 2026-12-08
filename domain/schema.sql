CREATE TABLE IF NOT EXISTS props (
  prop TEXT PRIMARY KEY,
  category TEXT NOT NULL,
  caption TEXT NOT NULL,
  family TEXT NOT NULL,
  revision INTEGER NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('ready','hold','withdrawn'))
);
CREATE TABLE IF NOT EXISTS measurements (
  prop TEXT NOT NULL REFERENCES props(prop),
  edition INTEGER NOT NULL,
  width_mm INTEGER NOT NULL CHECK(width_mm>0),
  depth_mm INTEGER NOT NULL CHECK(depth_mm>0),
  height_mm INTEGER NOT NULL CHECK(height_mm>0),
  grams INTEGER NOT NULL CHECK(grams>0),
  provenance TEXT NOT NULL,
  measured INTEGER NOT NULL,
  observed INTEGER NOT NULL,
  PRIMARY KEY(prop,edition)
);
