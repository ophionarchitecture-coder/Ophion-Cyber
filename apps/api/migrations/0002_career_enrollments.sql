-- 0002: career path enrollment (follow a path; progress is derived, never stored)
CREATE TABLE IF NOT EXISTS career_path_enrollments (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  career_path_id TEXT NOT NULL REFERENCES career_paths(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  PRIMARY KEY (user_id, career_path_id)
);
CREATE INDEX IF NOT EXISTS idx_career_enrollments_path ON career_path_enrollments(career_path_id);
