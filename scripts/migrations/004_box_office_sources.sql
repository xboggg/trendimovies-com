-- Which news reports gave the figure. Rows without it are older data the site no longer shows.
ALTER TABLE box_office_weekly ADD COLUMN IF NOT EXISTS sources TEXT;
NOTIFY pgrst, 'reload schema';
