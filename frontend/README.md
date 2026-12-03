# DependencyDoctor frontend

React + TypeScript + Tailwind, one page. Graph drawn with React Flow, laid out with dagre.

```bash
npm install
npm run dev        # http://localhost:5173  (backend must run on :8000)
```

Vite proxies `/api` to `http://localhost:8000`, so the browser only ever talks to one origin.

| File | Purpose |
|---|---|
| `src/App.tsx` | Upload, polling, summary cards, tabs |
| `src/api.ts` | Typed fetch wrappers + `waitForScan` polling |
| `src/types.ts` | TypeScript mirror of the backend report JSON |
| `src/components/DependencyGraph.tsx` | dagre layout → React Flow nodes/edges, colour by status |
| `src/components/Findings.tsx` | Conflicts, vulnerabilities, recommendations, parse issues |
