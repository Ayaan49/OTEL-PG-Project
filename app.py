import os
import time
import psycopg2
from opentelemetry import trace, metrics
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.psycopg2 import Psycopg2Instrumentor

# Metrics SDK
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter

# Configure OpenTelemetry Resource
resource = Resource.create({"service.name": "python-postgresql-app"})

# Configure Tracer Provider (for Traces)
tracer_provider = TracerProvider(resource=resource)
otlp_trace_exporter = OTLPSpanExporter(
    endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://jaeger:4317"),
    insecure=True
)
span_processor = BatchSpanProcessor(otlp_trace_exporter)
tracer_provider.add_span_processor(span_processor)
trace.set_tracer_provider(tracer_provider)

# Configure Meter Provider (for Metrics)
otlp_metric_exporter = OTLPMetricExporter(
    endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317"),
    insecure=True
)
metric_reader = PeriodicExportingMetricReader(otlp_metric_exporter)
meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
metrics.set_meter_provider(meter_provider)

# Get Tracer and Meter instances
tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)

# Define ONE simple metric
db_operations_total = meter.create_counter(
    name="db.operations.total",
    description="Total number of database operations.",
    unit="{operations}"
)

# Instrument psycopg2
Psycopg2Instrumentor().instrument()

def get_db_connection():
    max_attempts = 5
    current_attempt = 0
    while current_attempt < max_attempts:
        try:
            conn = psycopg2.connect(
                host=os.getenv("DB_HOST", "postgres"),
                database=os.getenv("DB_NAME", "testdb"),
                user=os.getenv("DB_USER", "user"),
                password=os.getenv("DB_PASSWORD", "password")
            )
            print(f"Successfully connected to PostgreSQL on attempt {current_attempt + 1}")
            return conn
        except psycopg2.OperationalError as e:
            print(f"Attempt {current_attempt + 1} failed to connect to PostgreSQL: {e}")
            current_attempt += 1
            time.sleep(2)
    raise Exception("Failed to connect to PostgreSQL after multiple attempts")

def create_table():
    with tracer.start_as_current_span("create_table"):
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DROP TABLE IF EXISTS users;")
        cur.execute("CREATE TABLE users (id SERIAL PRIMARY KEY, name VARCHAR(100), email VARCHAR(100));")
        conn.commit()
        cur.close()
        conn.close()
        # Add metric recording - just one line!
        db_operations_total.add(2, attributes={"operation": "create_table"})
        print("Table 'users' created successfully.")

def insert_user(name, email):
    with tracer.start_as_current_span("insert_user") as span:
        span.set_attribute("user.name", name)
        span.set_attribute("user.email", email)
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO users (name, email) VALUES (%s, %s);", (name, email))
        conn.commit()
        cur.close()
        conn.close()
        # Add metric recording - just one line!
        db_operations_total.add(1, attributes={"operation": "insert_user"})
        print(f"User {name} inserted successfully.")

def get_users():
    with tracer.start_as_current_span("get_users"):
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users;")
        users = cur.fetchall()
        cur.close()
        conn.close()
        # Add metric recording - just one line!
        db_operations_total.add(1, attributes={"operation": "get_users"})
        print("Retrieved users:", users)
        return users

def update_user_email(name, new_email):
    with tracer.start_as_current_span("update_user_email") as span:
        span.set_attribute("user.name", name)
        span.set_attribute("user.new_email", new_email)
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("UPDATE users SET email = %s WHERE name = %s;", (new_email, name))
        conn.commit()
        cur.close()
        conn.close()
        # Add metric recording - just one line!
        db_operations_total.add(1, attributes={"operation": "update_user_email"})
        print(f"Email for {name} updated to {new_email}.")

def delete_user(name):
    with tracer.start_as_current_span("delete_user") as span:
        span.set_attribute("user.name", name)
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM users WHERE name = %s;", (name,))
        conn.commit()
        cur.close()
        conn.close()
        # Add metric recording - just one line!
        db_operations_total.add(1, attributes={"operation": "delete_user"})
        print(f"User {name} deleted successfully.")

if __name__ == "__main__":
    print("Starting PostgreSQL OpenTelemetry Ultra-Minimal Metrics & Traces Demo...")
    create_table()
    insert_user("Alice", "alice@example.com")
    insert_user("Bob", "bob@example.com")
    get_users()
    update_user_email("Alice", "alice.new@example.com")
    get_users()
    delete_user("Bob")
    get_users()
    print("Demo finished. Check Jaeger (http://localhost:16686) for traces and Prometheus (http://localhost:9090) for metrics.")


