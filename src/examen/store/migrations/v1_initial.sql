-- src/examen/store/migrations/v1_initial.sql
-- Examen history database, schema v1.

CREATE TABLE schema_meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
INSERT INTO schema_meta(key, value) VALUES ('schema_version', '1');

CREATE TABLE repo (
  repo_id          INTEGER PRIMARY KEY AUTOINCREMENT,
  canonical_path   TEXT    UNIQUE NOT NULL,
  display_name     TEXT    NOT NULL,
  first_seen_at    TEXT    NOT NULL,
  last_session_at  TEXT
);

CREATE TABLE session (
  session_id              TEXT    PRIMARY KEY,
  repo_id                 INTEGER NOT NULL REFERENCES repo(repo_id),
  commit_sha              TEXT    NOT NULL,
  branch                  TEXT,
  mode_kind               TEXT    NOT NULL,
  mode_params_json        TEXT    NOT NULL,
  artifact_path           TEXT    NOT NULL,
  generator_model         TEXT    NOT NULL,
  codegraph_version       TEXT    NOT NULL,
  generated_at            TEXT    NOT NULL,
  started_at              TEXT,
  completed_at            TEXT,
  total_questions_shown   INTEGER,
  overall_score           REAL,
  overall_calibration     REAL
);
CREATE INDEX idx_session_repo_time ON session(repo_id, started_at DESC);

CREATE TABLE topic (
  topic_id        INTEGER PRIMARY KEY AUTOINCREMENT,
  repo_id         INTEGER NOT NULL REFERENCES repo(repo_id),
  stable_key      TEXT    NOT NULL,
  current_label   TEXT    NOT NULL,
  UNIQUE(repo_id, stable_key)
);

CREATE TABLE topic_session (
  session_id              TEXT    NOT NULL REFERENCES session(session_id),
  topic_id                INTEGER NOT NULL REFERENCES topic(topic_id),
  questions_count         INTEGER NOT NULL,
  topic_score             REAL    NOT NULL,
  topic_calibration       REAL    NOT NULL,
  floor_difficulty        INTEGER,
  cluster_file_set_json   TEXT    NOT NULL,
  PRIMARY KEY (session_id, topic_id)
);

CREATE TABLE answer (
  session_id            TEXT    NOT NULL REFERENCES session(session_id),
  question_id           TEXT    NOT NULL,
  topic_id              INTEGER NOT NULL REFERENCES topic(topic_id),
  question_type         TEXT    NOT NULL,
  difficulty            INTEGER NOT NULL,
  is_drill              INTEGER NOT NULL,
  confidence            INTEGER NOT NULL,
  correctness           REAL    NOT NULL,
  score                 REAL    NOT NULL,
  miscalibration_delta  REAL    NOT NULL,
  shown_at              TEXT    NOT NULL,
  answered_at           TEXT    NOT NULL,
  PRIMARY KEY (session_id, question_id)
);
CREATE INDEX idx_answer_topic ON answer(topic_id, answered_at);
