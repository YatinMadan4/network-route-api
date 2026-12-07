# Network Route Optimization API

A Django REST Framework service that stores a network of servers (nodes) joined by
latency-weighted links (edges), finds the lowest-latency route between two servers,
and keeps a searchable history of route lookups.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The API runs at `http://localhost:8000`. Data is stored in SQLite (`db.sqlite3`).

## Try it in the browser

Open **http://localhost:8000/docs** (the root URL redirects there) for Swagger UI: every
endpoint with its request and response shapes. Pick one, click **Try it out**, edit the
example body, and press **Execute** to send a real request. The raw OpenAPI schema is at
`/schema`.

A quick walkthrough: add `ServerA`, `ServerB` and `ServerD` with `POST /nodes`, add edges
A→B (12.5), B→D (10.9) and A→D (30) with `POST /edges`, then ask `POST /routes/shortest`
for ServerA → ServerD (expect 23.4 via ServerB) and look at `GET /routes/history`.

Run the tests:

```bash
pytest
```

## Endpoints

All request and response bodies are JSON (`Content-Type: application/json`).

### 1. Add node: `POST /nodes`

```bash
curl -X POST localhost:8000/nodes -H "Content-Type: application/json" -d '{"name": "ServerA"}'
```

`201` → `{"id": 1, "name": "ServerA"}`
`400` if the name is missing, blank, or already taken.

### 2. Add edge: `POST /edges`

```bash
curl -X POST localhost:8000/edges -H "Content-Type: application/json" \
  -d '{"source": "ServerA", "destination": "ServerB", "latency": 12.5}'
```

`201` → `{"id": 1, "source": "ServerA", "destination": "ServerB", "latency": 12.5}`
`400` if source/destination is missing, a node is not found, latency is not a positive
finite number, the edge already exists, or source equals destination.

### 3. Shortest route: `POST /routes/shortest`

```bash
curl -X POST localhost:8000/routes/shortest -H "Content-Type: application/json" \
  -d '{"source": "ServerA", "destination": "ServerD"}'
```

`200` → `{"total_latency": 23.4, "path": ["ServerA", "ServerB", "ServerD"]}`
`404` → `{"error": "No path exists between ServerA and ServerD"}`
`400` if a node is missing or does not exist.

### 4. Route history: `GET /routes/history`

Optional query parameters: `source`, `destination`, `limit` (positive integer),
`date_from`, `date_to` (both inclusive). Dates accept a full ISO 8601 timestamp
(`2026-02-20T14:00:00Z`, used exactly) or a bare date (`2026-02-20`), which means the
whole UTC day: `date_from` starts at 00:00:00 and `date_to` ends at 23:59:59.999999.

```bash
curl "localhost:8000/routes/history?source=ServerA&limit=10"
```

`200` →

```json
[
  {
    "id": 1,
    "source": "ServerA",
    "destination": "ServerD",
    "total_latency": 23.4,
    "path": ["ServerA", "ServerB", "ServerD"],
    "created_at": "2026-02-20T14:32:00Z"
  }
]
```

`400` for a bad `limit`, an unparseable date, or `date_from` later than `date_to`.

### 5. List nodes and edges: `GET /nodes`, `GET /edges`

```bash
curl localhost:8000/nodes
curl localhost:8000/edges
```

`200` → every node (`{"id", "name"}`) or edge (`{"id", "source", "destination", "latency"}`),
ordered by id.

### 6. Delete a node or edge: `DELETE /nodes/{id}`, `DELETE /edges/{id}`

```bash
curl -X DELETE localhost:8000/nodes/2
curl -X DELETE localhost:8000/edges/1
```

`204` with an empty body on success; `404` → `{"error": "Node 2 not found"}` if the id does not exist.
Deleting a node also deletes every edge into or out of it. Route history is unchanged.

## How it works

### Network

- Edges are one-way: `A → B` carries traffic from A to B only. `B → A` is a separate edge.
- Node names are case-sensitive and trimmed of surrounding spaces on every endpoint:
  `" ServerA "` finds `ServerA`, but `servera` does not.
- Duplicate nodes and edges are rejected by validation and by database constraints, so
  concurrent identical requests cannot create duplicates.

### Shortest route

- Dijkstra's algorithm (`network/services.py`) finds the route; every latency is positive,
  which is what the algorithm requires. Each lookup loads the graph in one query.
- Routes are ranked by total latency, then fewer hops, then the path's node names
  alphabetically, so equal-cost routes always give the same answer regardless of the order
  edges were added.
- Latencies are compared and returned rounded to 6 decimal places, so float noise
  (`12.5 + 10.9` = `23.400000000000002`) cannot affect ranking and responses show `23.4`.

### History

- Each successful lookup (200) is saved; lookups returning 404 or 400 are not.
- A record keeps node names as text and the route as it was answered, so it stays the same
  when the network changes later.
- Results are newest first, so `limit=N` returns the N most recent lookups.

### Paths

- Endpoints have no trailing slash (`/nodes`); a trailing slash is accepted too.

## Project layout

```
config/            Django settings and root URLs
network/
  models.py        Node, Edge, RouteQuery
  serializers.py   request validation and response shapes
  services.py      Dijkstra + shortest-route lookup
  views.py         API views
  urls.py          routes
  tests/           pytest suite (Dijkstra unit tests + API tests)
```
