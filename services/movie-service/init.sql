CREATE TABLE IF NOT EXISTS movies (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    genre VARCHAR(100),
    duration_min INT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS screenings (
    id SERIAL PRIMARY KEY,
    movie_id INT NOT NULL REFERENCES movies(id) ON DELETE CASCADE,
    hall_id INT NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL,
    price NUMERIC(10,2) NOT NULL DEFAULT 8.50
);

INSERT INTO movies (title, genre, duration_min, description) VALUES
    ('The Matrix', 'Sci-Fi', 136, 'A hacker discovers the simulated nature of reality.'),
    ('Inception', 'Sci-Fi', 148, 'A thief steals corporate secrets through dream-sharing technology.');

INSERT INTO screenings (movie_id, hall_id, starts_at, price) VALUES
    (1, 1, now() + interval '1 day', 8.50),
    (2, 1, now() + interval '2 days', 9.50);
