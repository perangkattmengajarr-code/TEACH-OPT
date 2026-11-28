# TEACH-OPT CP-SAT Optimizer API
Deploy this separate service on Render/Railway/Fly.io (not as static Vercel hosting).
- Build: Dockerfile
- Health endpoint: `/health`
- Optimization endpoint: `POST /optimize`
- Input: teachers (id, name, actual_jp, qualified_subject_ids), groups (id, subject_id, subject_name, jp)
- Actual teaching loads are immutable. The solver assigns only student-demand-derived XI elective groups, only to qualified teachers, and never above 36 JP.
- Unassigned groups are returned explicitly. It does not create artificial groups to fill teachers' workload.
Before production, restrict CORS `allow_origins` to the exact deployed Vercel origin and add service authentication/rate limits.
