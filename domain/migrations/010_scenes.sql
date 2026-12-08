CREATE TABLE IF NOT EXISTS scene_plans (
  scene TEXT PRIMARY KEY,
  act TEXT NOT NULL,
  revision INTEGER NOT NULL,
  doors_open INTEGER NOT NULL,
  strike_at INTEGER NOT NULL CHECK(strike_at>doors_open),
  max_total_g INTEGER NOT NULL,
  signed INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS positions (
  scene TEXT NOT NULL REFERENCES scene_plans(scene),
  position TEXT NOT NULL,
  requested TEXT NOT NULL REFERENCES props(prop),
  role TEXT NOT NULL CHECK(role IN ('background','foreground','handled')),
  width_mm INTEGER NOT NULL,
  depth_mm INTEGER NOT NULL,
  height_mm INTEGER NOT NULL,
  anchor TEXT NOT NULL CHECK(anchor IN ('right','both','fixed')),
  PRIMARY KEY(scene,position)
);
