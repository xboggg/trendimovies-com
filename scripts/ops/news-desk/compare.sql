-- Comparison cards posted to the Telegram channel (private; one row per card).
BEGIN;
CREATE TABLE IF NOT EXISTS tg_compare_posts (
  id         serial PRIMARY KEY,
  kind       text NOT NULL,                 -- 'box' | 'ranked' | 'versus' | 'weekend' | 'birthday'
  topic_key  text NOT NULL,                 -- e.g. 'year:2016', 'director:1234', 'vs:1-2', 'weekend:2026-12-27'
  film_ids   integer[] NOT NULL DEFAULT '{}',
  status     text NOT NULL,                 -- 'sending' | 'sent' | 'failed' | 'unknown'
  message_id bigint,
  error      text,
  created_at timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON tg_compare_posts FROM PUBLIC;
REVOKE ALL ON tg_compare_posts FROM web_anon;
GRANT ALL ON tg_compare_posts TO trendimovies;
GRANT ALL ON SEQUENCE tg_compare_posts_id_seq TO trendimovies;
COMMIT;
