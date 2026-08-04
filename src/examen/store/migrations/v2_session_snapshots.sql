-- Examen history database, schema v2.
-- Preserve immutable quiz context, answer selections, resume state, and raw accuracy.

ALTER TABLE session ADD COLUMN artifact_json TEXT;
ALTER TABLE session ADD COLUMN current_question_id TEXT;
ALTER TABLE session ADD COLUMN current_question_shown_at TEXT;
ALTER TABLE session ADD COLUMN overall_accuracy REAL;

ALTER TABLE topic_session ADD COLUMN topic_accuracy REAL;

ALTER TABLE answer ADD COLUMN selected_choices_json TEXT;
ALTER TABLE answer ADD COLUMN answer_sequence INTEGER;

UPDATE answer AS target
SET answer_sequence = (
  SELECT COUNT(*)
  FROM answer AS prior
  WHERE prior.session_id = target.session_id
    AND (
      prior.answered_at < target.answered_at
      OR (
        prior.answered_at = target.answered_at
        AND prior.question_id <= target.question_id
      )
    )
);
CREATE UNIQUE INDEX idx_answer_session_sequence
  ON answer(session_id, answer_sequence);

CREATE TRIGGER session_artifact_immutable
BEFORE UPDATE OF artifact_json ON session
WHEN OLD.artifact_json IS NOT NULL
  AND NEW.artifact_json IS NOT OLD.artifact_json
BEGIN
  SELECT RAISE(ABORT, 'session artifact snapshot is immutable');
END;

UPDATE schema_meta SET value = '2' WHERE key = 'schema_version';
