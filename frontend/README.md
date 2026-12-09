# MavRoutiq frontend

React + TypeScript + Vite dashboard for MavRoutiq. In production FastAPI serves
`frontend/dist` from the same origin as the API, so a single process serves the
whole site (see the root `Dockerfile` and `app/main.py`).

## Development

```powershell
npm.cmd install
npm.cmd run dev          # http://localhost:5173, API defaults to http://127.0.0.1:8000
npm.cmd test
npm.cmd run build        # writes dist/, typechecks first
npm.cmd run lint
```

The API client reads `VITE_API_BASE_URL` at build time. In development it
defaults to `http://127.0.0.1:8000`; production builds call the API on their
own origin. See the root `README.md` for the full project setup.
