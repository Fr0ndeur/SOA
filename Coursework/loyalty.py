from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from common import CompletionInput, CompletionView, CustomerId, LoyaltyView, db


BONUS_EVERY = 5


@asynccontextmanager
async def lifespan(app):
    with db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS completions (
                ride_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL, ordinal INTEGER NOT NULL,
                UNIQUE (customer_id, ordinal)
            );
            CREATE TABLE IF NOT EXISTS bonus_grants (
                ride_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS grants_by_customer ON bonus_grants(customer_id);
        """)
    yield


app = FastAPI(title="Loyalty", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/internal/ride-completions", response_model=CompletionView,
          responses={409: {"description": "Ride already attributed to another customer"}})
def receive_completion(completion: CompletionInput):
    ride_id = str(completion.ride_id)
    with db(write=True) as connection:
        existing = connection.execute(
            "SELECT customer_id, ordinal FROM completions WHERE ride_id=?", (ride_id,)
        ).fetchone()
        if existing is not None:
            if existing["customer_id"] != completion.customer_id:
                raise HTTPException(409, "Ride already attributed to another customer")
            ordinal = existing["ordinal"]
        else:
            ordinal = connection.execute(
                "SELECT COALESCE(MAX(ordinal), 0) + 1 FROM completions WHERE customer_id=?",
                (completion.customer_id,),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO completions VALUES (?, ?, ?)", (ride_id, completion.customer_id, ordinal)
            )
            if ordinal % BONUS_EVERY == 0:
                connection.execute("INSERT INTO bonus_grants VALUES (?, ?)", (ride_id, completion.customer_id))
    return {**completion.model_dump(), "ordinal": ordinal, "bonus_earned": ordinal % BONUS_EVERY == 0}


@app.get("/customers/{customer_id}", response_model=LoyaltyView)
def summary(customer_id: CustomerId):
    with db() as connection:
        counts = connection.execute(
            """SELECT
                (SELECT COUNT(*) FROM completions WHERE customer_id=?) AS rides,
                (SELECT COUNT(*) FROM bonus_grants WHERE customer_id=?) AS bonuses""",
            (customer_id, customer_id),
        ).fetchone()
    return {
        "customer_id": customer_id,
        "completed_rides": counts["rides"],
        "bonuses": counts["bonuses"],
        "rides_until_next_bonus": BONUS_EVERY - counts["rides"] % BONUS_EVERY,
    }
