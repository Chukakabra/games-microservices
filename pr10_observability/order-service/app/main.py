import os
import uuid
import httpx
from fastapi import FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

resource = Resource.create({"service.name": "order-service"})
provider = TracerProvider(resource=resource)
otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://jaeger:4317")
processor = BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True))
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)

HTTPXClientInstrumentor().instrument()

app = FastAPI(title="Order Service (Observability)")

Instrumentator().instrument(app).expose(app)
FastAPIInstrumentor.instrument_app(app)

CATALOG_URL = os.getenv("CATALOG_URL", "http://catalog-service:8080")
ORDERS = []

@app.post("/orders")
async def create_order(game_id: int, quantity: int = 1):
    with tracer.start_as_current_span("process-new-order") as span:
        span.set_attribute("order.game_id", game_id)
        span.set_attribute("order.quantity", quantity)

        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{CATALOG_URL}/games/{game_id}")

        if resp.status_code != 200:
            raise HTTPException(status_code=400, detail="Game unavailable in catalog")

        game_data = resp.json()
        order = {
            "order_id": str(uuid.uuid4())[:8],
            "game_title": game_data["title"],
            "quantity": quantity,
            "total_price": game_data["price"] * quantity,
            "status": "CREATED",
        }
        ORDERS.append(order)
        return order

@app.get("/orders")
def list_orders():
    return ORDERS
