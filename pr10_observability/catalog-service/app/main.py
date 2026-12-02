import os
import time
import random
from fastapi import FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

resource = Resource.create({"service.name": "catalog-service"})
provider = TracerProvider(resource=resource)
otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://jaeger:4317")
processor = BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True))
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)

app = FastAPI(title="Catalog Service (Observability)")

Instrumentator().instrument(app).expose(app)

FastAPIInstrumentor.instrument_app(app)

GAMES_DB = {
    1: {"id": 1, "title": "Elden Ring Collector's Edition", "price": 19990, "stock": 5},
    2: {"id": 2, "title": "Cyberpunk 2077 Collector's Edition", "price": 17500, "stock": 3},
    3: {"id": 3, "title": "The Witcher 3 Collector's Edition", "price": 24990, "stock": 2},
}

@app.get("/games")
def list_games():
    return list(GAMES_DB.values())

@app.get("/games/{game_id}")
def get_game(game_id: int):
    with tracer.start_as_current_span("fetch-game-from-catalog") as span:
        span.set_attribute("game.id", game_id)
        time.sleep(random.uniform(0.02, 0.12))
        game = GAMES_DB.get(game_id)
        if not game:
            span.set_attribute("error", True)
            raise HTTPException(status_code=404, detail="Game not found")
        return game
