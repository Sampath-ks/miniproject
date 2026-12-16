-- Unified T20 cricket database (SQLite).
-- Master: competitions, teams, players
-- Transactional: matches, match_players, innings, deliveries
-- Performance: batting_stats, bowling_stats, player_performance

PRAGMA foreign_keys = ON;

CREATE TABLE competitions (
    competition_id   INTEGER PRIMARY KEY,
    code             TEXT NOT NULL UNIQUE,          -- IPL / SMAT / T20I
    name             TEXT NOT NULL
);

CREATE TABLE teams (
    team_id          INTEGER PRIMARY KEY,
    name             TEXT NOT NULL UNIQUE,          -- canonical name
    team_type        TEXT                           -- club / international
);

CREATE TABLE players (
    player_id        INTEGER PRIMARY KEY,
    cricsheet_id     TEXT UNIQUE,                   -- NULL only when the source had no id
    name             TEXT NOT NULL,
    needs_review     INTEGER NOT NULL DEFAULT 0     -- 1 = identity not confirmed by an id
);

CREATE TABLE matches (
    match_id           INTEGER PRIMARY KEY,
    source_match_id    TEXT NOT NULL UNIQUE,        -- Cricsheet id; blocks duplicate imports
    competition_id     INTEGER NOT NULL REFERENCES competitions(competition_id),
    season             TEXT,
    match_date         TEXT,                        -- ISO YYYY-MM-DD
    event_name         TEXT,
    match_number       TEXT,
    venue              TEXT,
    city               TEXT,
    team1_id           INTEGER NOT NULL REFERENCES teams(team_id),
    team2_id           INTEGER NOT NULL REFERENCES teams(team_id),
    toss_winner_id     INTEGER REFERENCES teams(team_id),
    toss_decision      TEXT,
    winner_id          INTEGER REFERENCES teams(team_id),
    win_by_runs        INTEGER,
    win_by_wickets     INTEGER,
    outcome            TEXT,                        -- no result / tie / NULL when there is a winner
    method             TEXT,                        -- e.g. D/L
    player_of_match_id INTEGER REFERENCES players(player_id),
    source_format      TEXT NOT NULL,               -- modern / legacy
    source_folder      TEXT NOT NULL
);

CREATE TABLE match_players (
    match_id         INTEGER NOT NULL REFERENCES matches(match_id),
    player_id        INTEGER NOT NULL REFERENCES players(player_id),
    team_id          INTEGER NOT NULL REFERENCES teams(team_id),
    PRIMARY KEY (match_id, player_id)
);

CREATE TABLE innings (
    innings_id       INTEGER PRIMARY KEY,
    match_id         INTEGER NOT NULL REFERENCES matches(match_id),
    innings_number   INTEGER NOT NULL,
    batting_team_id  INTEGER NOT NULL REFERENCES teams(team_id),
    bowling_team_id  INTEGER NOT NULL REFERENCES teams(team_id),
    total_runs       INTEGER NOT NULL,
    wickets          INTEGER NOT NULL,
    legal_balls      INTEGER NOT NULL,
    extras           INTEGER NOT NULL,
    is_super_over    INTEGER NOT NULL DEFAULT 0,
    UNIQUE (match_id, innings_number)
);

CREATE TABLE deliveries (
    delivery_id               INTEGER PRIMARY KEY,
    innings_id                INTEGER NOT NULL REFERENCES innings(innings_id),
    match_id                  INTEGER NOT NULL REFERENCES matches(match_id),
    seq                       INTEGER NOT NULL,     -- order within the innings
    over_number               INTEGER NOT NULL,     -- 0-based
    ball_in_over              INTEGER NOT NULL,
    phase                     TEXT NOT NULL,        -- powerplay / middle / death
    striker_id                INTEGER NOT NULL REFERENCES players(player_id),
    non_striker_id            INTEGER REFERENCES players(player_id),
    bowler_id                 INTEGER NOT NULL REFERENCES players(player_id),
    runs_off_bat              INTEGER NOT NULL,
    extras                    INTEGER NOT NULL,
    wides                     INTEGER NOT NULL,
    noballs                   INTEGER NOT NULL,
    byes                      INTEGER NOT NULL,
    legbyes                   INTEGER NOT NULL,
    penalty                   INTEGER NOT NULL,
    is_legal                  INTEGER NOT NULL,
    wicket_type               TEXT,
    player_dismissed_id       INTEGER REFERENCES players(player_id),
    other_wicket_type         TEXT,
    other_player_dismissed_id INTEGER REFERENCES players(player_id),
    fielder_id                INTEGER REFERENCES players(player_id),
    UNIQUE (innings_id, seq)
);

CREATE TABLE batting_stats (
    innings_id        INTEGER NOT NULL REFERENCES innings(innings_id),
    player_id         INTEGER NOT NULL REFERENCES players(player_id),
    match_id          INTEGER NOT NULL REFERENCES matches(match_id),
    team_id           INTEGER NOT NULL REFERENCES teams(team_id),
    batting_position  INTEGER NOT NULL,             -- order of arrival at the crease
    runs              INTEGER NOT NULL,
    balls_faced       INTEGER NOT NULL,
    fours             INTEGER NOT NULL,
    sixes             INTEGER NOT NULL,
    dots              INTEGER NOT NULL,
    is_out            INTEGER NOT NULL,
    dismissal_type    TEXT,
    dismissed_by_id   INTEGER REFERENCES players(player_id),  -- bowler, if a bowler wicket
    strike_rate       REAL,
    PRIMARY KEY (innings_id, player_id)
);

CREATE TABLE bowling_stats (
    innings_id        INTEGER NOT NULL REFERENCES innings(innings_id),
    player_id         INTEGER NOT NULL REFERENCES players(player_id),
    match_id          INTEGER NOT NULL REFERENCES matches(match_id),
    team_id           INTEGER NOT NULL REFERENCES teams(team_id),
    legal_balls       INTEGER NOT NULL,
    runs_conceded     INTEGER NOT NULL,
    wickets           INTEGER NOT NULL,             -- bowler-credited only
    maidens           INTEGER NOT NULL,
    dots              INTEGER NOT NULL,
    fours_conceded    INTEGER NOT NULL,
    sixes_conceded    INTEGER NOT NULL,
    wides             INTEGER NOT NULL,
    noballs           INTEGER NOT NULL,
    economy           REAL,
    PRIMARY KEY (innings_id, player_id)
);

CREATE TABLE player_performance (
    player_id            INTEGER PRIMARY KEY REFERENCES players(player_id),
    matches              INTEGER NOT NULL,
    bat_innings          INTEGER NOT NULL,
    runs                 INTEGER NOT NULL,
    balls_faced          INTEGER NOT NULL,
    not_outs             INTEGER NOT NULL,
    highest_score        INTEGER,
    fifties              INTEGER NOT NULL,
    hundreds             INTEGER NOT NULL,
    fours                INTEGER NOT NULL,
    sixes                INTEGER NOT NULL,
    batting_average      REAL,                      -- runs / dismissals
    batting_strike_rate  REAL,                      -- runs / balls * 100
    bowl_innings         INTEGER NOT NULL,
    legal_balls_bowled   INTEGER NOT NULL,
    runs_conceded        INTEGER NOT NULL,
    wickets              INTEGER NOT NULL,
    maidens              INTEGER NOT NULL,
    best_bowling         TEXT,                      -- e.g. 4/17
    economy              REAL,                      -- runs / legal balls * 6
    bowling_average      REAL,                      -- runs / wickets
    bowling_strike_rate  REAL                       -- legal balls / wickets
);

CREATE INDEX idx_matches_competition ON matches(competition_id, season);
CREATE INDEX idx_deliveries_match    ON deliveries(match_id);
CREATE INDEX idx_deliveries_striker  ON deliveries(striker_id);
CREATE INDEX idx_deliveries_bowler   ON deliveries(bowler_id);
CREATE INDEX idx_batting_player      ON batting_stats(player_id);
CREATE INDEX idx_bowling_player      ON bowling_stats(player_id);
CREATE INDEX idx_match_players_player ON match_players(player_id);

-- Provenance of this build: when it was built, from which download, and the
-- data's date range. Shown on the dashboard as "data last updated".
CREATE TABLE meta (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
