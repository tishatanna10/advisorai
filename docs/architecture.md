# AdvisorAI architecture

The Vite React client communicates with FastAPI through a small Axios service. JWT bearer tokens protect all student data. FastAPI owns validation, weighted career scoring, PDF generation, and SQLAlchemy persistence in `advisorai.db`.

Core entities are User, Profile, and Assessment. Recommendations, roadmap, skill gap, colleges, chat, and report are deterministic API views derived from that persisted student context, making their guidance explainable and fast.
