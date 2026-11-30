# Netpulse Device API

A small FastAPI modular monolith with an in-memory device repository.

Install dependencies and start the development server:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; interactive docs are at `/docs`.

Devices and alerts are stored in memory, so restarting the server resets them.