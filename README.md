# 🎬 CineBook – rezervacija kino vstopnic

**Skupina:** sedež404 | **RV5**

CineBook je spletna aplikacija za rezervacijo kino vstopnic, zgrajena z mikrostoritvami. Uporabnik si ogleda filme, izbere projekcijo, izbere sedeže in jih rezervira. Plačilo je samo simulirano. Ko uporabnik izbere sedeže, se ti za nekaj minut zaklenejo, da jih ne more izbrati še kdo drug.

## Tehnologije

- **Backend:** Python — FastAPI (user-service, reservation-service), Flask (movie-service, hall-seat-service)
- **Baze:** PostgreSQL (vsaka storitev ima svojo bazo)
- **Zagon:** Docker Compose (vsaka storitev in baza tečeta v svojem kontejnerju)
- **Frontend:** Vue 3 + Vite + Vue Router
- **Avtentikacija:** JWT
- **Komunikacija med storitvami:** REST

## Ekipa in delitev dela

| Član | Mikrostoritve |
|------|---------------|
| Anja Popović | API Gateway (Frontend API) |
| Kristina Anđelković | Movie Service, Hall & Seat Service |
| Bor Silič | User Service, Reservation Service |

## Arhitektura

![Shema mikrostoritev CineBook](shema.png)

Frontend komunicira **samo** z API Gatewayem.

## Struktura repozitorija

```
cinebook/
├── services/
│   ├── user-service/         # Bor — FastAPI (main.py)
│   ├── reservation-service/  # Bor — FastAPI (main.py)
│   ├── movie-service/        # Kristina — Flask (app.py)
│   └── hall-seat-service/    # Kristina — Flask (app.py)
├── docker-compose.yml
├── .env.example
├── gateway/                  # Anja — FastAPI (main.py)
├── frontend/                 # Anja — Vue 3 + Vite
└── README.md
```

Vsak dela v svoji mapi, tako se izognemo konfliktom.

## Mikrostoritve in API

### API Gateway – Anja Popović (v izdelavi, vrata 8000)
Edina vstopna točka za frontend. Preveri JWT žeton in zahtevo pošlje naprej na pravo storitev. Nima svoje baze.

| Metoda | Pot | Opis |
|--------|-----|------|
| ANY | `/api/*` | posreduje zahtevo ustrezni storitvi |

### Movie Service (`services/movie-service`, Flask) – Kristina Anđelković
Hrani filme in termine projekcij. Baza: **moviedb**.

| Metoda | Pot | Opis |
|--------|-----|------|
| GET | `/movies` | seznam filmov |
| GET | `/movies/{movie_id}` | podrobnosti filma |
| POST | `/movies` | doda film |
| PUT | `/movies/{movie_id}` | posodobi film |
| DELETE | `/movies/{movie_id}` | izbriše film |
| GET | `/screenings/{screening_id}` | podatki o terminu |
| POST | `/screenings` | doda termin |

### Hall & Seat Service (`services/hall-seat-service`, Flask) – Kristina Anđelković
Hrani dvorane in sedeže ter skrbi za začasno zaklepanje sedežev. Baza: **halldb**.

| Metoda | Pot | Opis |
|--------|-----|------|
| GET | `/halls` | seznam dvoran |
| PUT | `/halls/{hall_id}` | posodobi dvorano |
| DELETE | `/halls/{hall_id}` | izbriše dvorano |
| GET | `/screenings/{screening_id}/seats` | prosti in zasedeni sedeži |
| POST | `/seats/lock` | začasno zaklene sedeže |
| POST | `/seats/release` | sprosti sedeže |

### User Service (`services/user-service`, FastAPI) – Bor Silič
Registracija in prijava uporabnikov. Ob prijavi vrne JWT žeton. Baza: **userdb**.

| Metoda | Pot | Opis |
|--------|-----|------|
| POST | `/register` | registracija |
| POST | `/login` | prijava, vrne JWT |
| GET | `/users` | seznam uporabnikov |
| GET | `/users/{user_id}` | podatki o uporabniku |
| PUT | `/users/{user_id}` | posodobi uporabnika |
| DELETE | `/users/{user_id}` | izbriše uporabnika |

### Reservation Service (`services/reservation-service`, FastAPI) – Bor Silič
Ustvari rezervacijo in simulira plačilo. Baza: **reservationdb**.

| Metoda | Pot | Opis |
|--------|-----|------|
| POST | `/reservations` | nova rezervacija |
| GET | `/reservations/me` | moje rezervacije |
| GET | `/reservations/{reservation_id}` | podrobnosti rezervacije |
| PUT | `/reservations/{reservation_id}` | posodobi rezervacijo |
| POST | `/reservations/{reservation_id}/pay` | simulirano plačilo |
| DELETE | `/reservations/{reservation_id}` | preklic rezervacije |

## Potek rezervacije

Vse zahteve gredo čez API Gateway. Ko uporabnik naredi rezervacijo, Reservation Service preko REST klicev:

1. pri **User Service** preveri uporabnika,
2. pri **Movie Service** preveri termin,
3. pri **Hall & Seat Service** zaklene sedeže.

Če je vse v redu, se rezervacija shrani in uporabnik jo lahko plača.

## Zagon

Vse storitve in baze zaženemo z enim ukazom (po potrebi najprej zgradi slike, nato požene v ozadju):

```bash
sudo docker compose up --build -d
```

Ustavitev:

```bash
sudo docker compose down        # ustavi kontejnerje, podatki ostanejo
sudo docker compose down -v     # ustavi in zbriše še volumne (svež začetek)
```

Opombe:

- Datoteke `init.sql` morajo ostati berljive za vse (mode 644) — postgres kontejnerji jih berejo prek bind mounta kot uporabnik `postgres`.
- Privzete prijavne podatke za baze najdeš v `.env.example` (po potrebi prekopiraj v `.env`).

Frontend je po zagonu na **http://localhost:8080**, API Gateway na **http://localhost:8000** (`/api/*`).

### Razvoj frontenda (Anja)

Potrebuješ Node.js 22 LTS. Backend + gateway naj tečejo v Dockerju, frontend pa lokalno z vročim osveževanjem:

```bash
cd frontend
npm install      # samo prvič
npm run dev      # http://localhost:5173, /api/* gre na gateway (vrata 8000)
```

Smoke test (vsaka storitev ima `GET /health`):

```bash
curl http://localhost:8001/health   # user-service
curl http://localhost:8002/health   # reservation-service
curl http://localhost:8003/health   # movie-service
curl http://localhost:8004/health   # hall-seat-service
```

Vrata na hostu (znotraj kontejnerja vsaka storitev posluša na vratih 8000):

| Storitev | Vrata na hostu | Baza | Vrata baze na hostu |
|----------|----------------|------|---------------------|
| API Gateway | 8000 | — | — |
| Frontend (nginx) | 8080 | — | — |
| User Service | 8001 | userdb | 5432 |
| Reservation Service | 8002 | reservationdb | 5433 |
| Movie Service | 8003 | moviedb | 5434 |
| Hall & Seat Service | 8004 | halldb | 5435 |

Do baz na hostu dostopamo samo prek `127.0.0.1`.

## Pravila za delo z Gitom

1. Pred začetkom dela vedno naredi **Pull**.
2. Delaj samo v svoji mapi.
3. Pogosto naredi **Commit** s kratkim opisom (npr. `dodan GET /movies`).
4. Na koncu naredi **Push**.

---

## Docker scaffold (postavitev)

Repo trenutno vsebuje Docker scaffold za štiri backend storitve, vsaka s svojo PostgreSQL bazo (glej `docker-compose.yml`). API gateway + Vue frontend se dodata kasneje. Pregled storitev, tehnologij in vrat je v razdelkih zgoraj.

### Naslednji koraki

Vsak član implementira placeholder endpointe (HTTP 501 z komentarjem `# TODO(...)`, npr. `# TODO(Bor)`) v svoji storitvi:

- Bor (član 3): `services/user-service/main.py`, `services/reservation-service/main.py`
- Kristina (član 2): `services/movie-service/app.py`, `services/hall-seat-service/app.py`
- Anja (član 1): API gateway + Vue frontend (še ni del tega scaffolda)
