# API Gateway - Anja
# Frontend klice samo gateway, gateway pa poslje zahtevo naprej pravi storitvi.

import json
import os

import httpx
import jwt
from fastapi import FastAPI, HTTPException, Request, Response

USER = os.getenv("USER_SERVICE_URL", "http://localhost:8001")
RESERVATION = os.getenv("RESERVATION_SERVICE_URL", "http://localhost:8002")
MOVIE = os.getenv("MOVIE_SERVICE_URL", "http://localhost:8003")
HALL = os.getenv("HALL_SEAT_SERVICE_URL", "http://localhost:8004")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")

app = FastAPI(title="CineBook API Gateway")


def find_service(path):
    if path.startswith("screenings/") and path.endswith("/seats"):
        return HALL
    first = path.split("/")[0]
    if first in ["register", "login", "users"]:
        return USER
    if first in ["movies", "screenings"]:
        return MOVIE
    if first in ["halls", "seats"]:
        return HALL
    if first == "reservations":
        return RESERVATION
    raise HTTPException(404, "Ta pot ne obstaja.")


def get_user_id(request):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Najprej se prijavi.")
    try:
        data = jwt.decode(auth[7:], JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Neveljaven zeton.")
    return int(data["sub"])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def proxy(path: str, request: Request):
    service = find_service(path)
    params = dict(request.query_params)
    body = await request.body()

    # rezervacije so samo za prijavljene, user_id vzamemo iz zetona
    if path.startswith("reservations"):
        user_id = get_user_id(request)
        if request.method == "POST" and path == "reservations":
            data = json.loads(body)
            data["user_id"] = user_id
            body = json.dumps(data)
        if path == "reservations/me":
            params["user_id"] = user_id

        # reservations/{id}, reservations/{id}/pay: samo za lastnika rezervacije
        parts = path.split("/")
        if len(parts) >= 2 and parts[1].isdigit():
            async with httpx.AsyncClient() as client:
                r = await client.get(f"{RESERVATION}/reservations/{parts[1]}")
            if r.status_code == 200 and r.json()["user_id"] != user_id:
                raise HTTPException(403, "To ni tvoja rezervacija.")

    # zeton posljemo naprej, da ga storitve lahko preverijo
    headers = {"Content-Type": "application/json"}
    if "Authorization" in request.headers:
        headers["Authorization"] = request.headers["Authorization"]

    async with httpx.AsyncClient() as client:
        try:
            r = await client.request(
                request.method,
                f"{service}/{path}",
                params=params,
                content=body,
                headers=headers,
            )
        except httpx.HTTPError:
            raise HTTPException(503, "Storitev ni dosegljiva.")

    return Response(r.content, r.status_code, media_type=r.headers.get("content-type"))
