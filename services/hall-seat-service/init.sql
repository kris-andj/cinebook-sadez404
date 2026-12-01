CREATE TABLE IF NOT EXISTS halls (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    rows INT NOT NULL,
    seats_per_row INT NOT NULL
);

CREATE TABLE IF NOT EXISTS seats (
    id SERIAL PRIMARY KEY,
    hall_id INT NOT NULL REFERENCES halls(id) ON DELETE CASCADE,
    seat_row CHAR(1) NOT NULL,
    seat_number INT NOT NULL,
    UNIQUE (hall_id, seat_row, seat_number)
);

CREATE TABLE IF NOT EXISTS seat_locks (
    id SERIAL PRIMARY KEY,
    screening_id INT NOT NULL,
    seat_id INT NOT NULL REFERENCES seats(id) ON DELETE CASCADE,
    lock_token VARCHAR(64) NOT NULL,
    locked_until TIMESTAMPTZ NOT NULL,
    UNIQUE (screening_id, seat_id)
);

INSERT INTO halls (name, rows, seats_per_row) VALUES ('Velika dvorana', 10, 12);

INSERT INTO seats (hall_id, seat_row, seat_number)
SELECT 1,
       chr(65 + r),
       s
FROM generate_series(0, 9) AS r
CROSS JOIN generate_series(1, 12) AS s;
