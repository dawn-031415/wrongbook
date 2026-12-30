-- 第 1 批：无外键依赖，可先建
CREATE TABLE sys_user (
  id       BIGSERIAL PRIMARY KEY,
  username VARCHAR(64) NOT NULL UNIQUE,
  password VARCHAR(128) NOT NULL
);
CREATE TABLE subject (
  id         BIGSERIAL PRIMARY KEY,
  name       VARCHAR(64) NOT NULL UNIQUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE error_type (
  id        BIGSERIAL PRIMARY KEY,
  code      VARCHAR(32) NOT NULL UNIQUE,
  name      VARCHAR(64) NOT NULL,
  is_severe BOOLEAN NOT NULL DEFAULT FALSE
);

-- 第 2 批：依赖 subject
CREATE TABLE chapter (
  id         BIGSERIAL PRIMARY KEY,
  name       VARCHAR(128) NOT NULL,
  subject_id BIGINT NOT NULL REFERENCES subject(id),
  parent_id  BIGINT REFERENCES chapter(id)
);
CREATE TABLE knowledge_point (
  id              BIGSERIAL PRIMARY KEY,
  name            VARCHAR(128) NOT NULL,
  subject_id      BIGINT NOT NULL REFERENCES subject(id),
  prerequisite_id BIGINT REFERENCES knowledge_point(id)
);

-- 第 3 批：依赖 chapter 与 error_type
CREATE TABLE wrong_question (
  id             BIGSERIAL PRIMARY KEY,
  chapter_id     BIGINT NOT NULL REFERENCES chapter(id),
  error_type_id  BIGINT REFERENCES error_type(id),
  title          TEXT NOT NULL,
  my_answer      TEXT,
  correct_answer TEXT NOT NULL,
  source         VARCHAR(128),
  occurred_at    DATE NOT NULL,
  image_path     VARCHAR(255),
  status         VARCHAR(16) NOT NULL DEFAULT '未复习'
                 CHECK (status IN ('未复习','已掌握','仍需巩固')),
  review_count   INT NOT NULL DEFAULT 0
);

-- 第 4 批：依赖 wrong_question 与 knowledge_point
CREATE TABLE question_tag (
  question_id BIGINT NOT NULL REFERENCES wrong_question(id),
  point_id    BIGINT NOT NULL REFERENCES knowledge_point(id),
  PRIMARY KEY (question_id, point_id)
);

-- 第 5 批：依赖 wrong_question，记录每次复习结果（供状态自动更新与后续掌握度建模）
CREATE TABLE review_record (
  id            BIGSERIAL PRIMARY KEY,
  question_id   BIGINT NOT NULL REFERENCES wrong_question(id),
  reviewed_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  is_correct    BOOLEAN NOT NULL,
  status        VARCHAR(16) NOT NULL,
  interval_index INT NOT NULL DEFAULT 0
);


-- 第 6 批：高频查询索引（按筛选条件、聚合字段与关联字段建立）
CREATE INDEX idx_wrong_question_occurred_at ON wrong_question (occurred_at);
CREATE INDEX idx_question_tag_point_id     ON question_tag (point_id);
CREATE INDEX idx_review_record_qid_time    ON review_record (question_id, reviewed_at);


-- 第 7 批：进阶与创新功能表（与任务 01 文档 5.1 节逐字一致）
CREATE TABLE mastery (
  point_id       BIGINT PRIMARY KEY REFERENCES knowledge_point(id),
  score          NUMERIC(5,2) NOT NULL DEFAULT 0,
  review_count   INT NOT NULL DEFAULT 0,
  correct_count  INT NOT NULL DEFAULT 0,
  last_review_at TIMESTAMP,
  updated_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE similar_question (
  id          BIGSERIAL PRIMARY KEY,
  point_id    BIGINT NOT NULL REFERENCES knowledge_point(id),
  title       TEXT NOT NULL,
  answer      TEXT,
  source_type VARCHAR(16) NOT NULL DEFAULT '题库'
);
CREATE TABLE similar_question_tag (
  similar_question_id BIGINT NOT NULL REFERENCES similar_question(id),
  point_id            BIGINT NOT NULL REFERENCES knowledge_point(id),
  PRIMARY KEY (similar_question_id, point_id)
);

-- 第 8 批：补齐任务 01 文档 5.3 节其余高频查询索引
CREATE INDEX idx_chapter_subject ON chapter(subject_id);
CREATE INDEX idx_wrong_chapter  ON wrong_question(chapter_id);
CREATE INDEX idx_wrong_error    ON wrong_question(error_type_id);
CREATE INDEX idx_similar_point  ON similar_question(point_id);
