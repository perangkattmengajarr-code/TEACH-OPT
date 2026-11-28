from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from ortools.sat.python import cp_model
from pydantic import BaseModel, Field
from typing import List

app = FastAPI(title="TEACH-OPT Optimization API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to your Vercel domain before production.
    allow_credentials=False,
    allow_methods=["POST", "GET", "OPTIONS"],
    allow_headers=["*"],
)

class Teacher(BaseModel):
    id: str
    name: str
    actual_jp: int = Field(ge=0)
    qualified_subject_ids: List[str]

class Group(BaseModel):
    id: str
    subject_id: str
    subject_name: str
    jp: int = Field(default=5, gt=0)

class OptimizeRequest(BaseModel):
    teachers: List[Teacher]
    groups: List[Group]
    min_jp: int = 24
    max_jp: int = 36

@app.get("/health")
def health():
    return {"status": "ok", "engine": "OR-Tools CP-SAT"}

@app.post("/optimize")
def optimize(req: OptimizeRequest):
    if req.min_jp <= 0 or req.max_jp < req.min_jp:
        raise HTTPException(400, "Rentang JP tidak valid")

    model = cp_model.CpModel()
    x = {}
    unassigned = {}
    load_expr = {}

    # Locked actual load is immutable. Only new XI elective groups are decision variables.
    for t in req.teachers:
        load_expr[t.id] = t.actual_jp
        for g in req.groups:
            if g.subject_id in t.qualified_subject_ids and t.actual_jp + g.jp <= req.max_jp:
                x[(g.id, t.id)] = model.NewBoolVar(f"x_{g.id}_{t.id}")
                load_expr[t.id] += g.jp * x[(g.id, t.id)]

    for g in req.groups:
        eligible = [x[(g.id, t.id)] for t in req.teachers if (g.id, t.id) in x]
        unassigned[g.id] = model.NewBoolVar(f"unassigned_{g.id}")
        model.Add(sum(eligible) + unassigned[g.id] == 1)

    # Penalize unassigned student groups most strongly; then reduce teachers below 24 JP.
    shortfalls = []
    for t in req.teachers:
        short = model.NewIntVar(0, req.min_jp, f"shortfall_{t.id}")
        model.Add(short >= req.min_jp - load_expr[t.id])
        shortfalls.append(short)

    # Soft balance: minimize the gap from the 24 JP minimum without inventing student groups.
    model.Minimize(
        100000 * sum(unassigned.values()) +
        100 * sum(shortfalls)
    )
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    solver.parameters.num_search_workers = 8
    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise HTTPException(422, "Solver tidak menemukan solusi yang layak")

    allocations = []
    unallocated = []
    totals = {t.id: t.actual_jp for t in req.teachers}
    teacher_names = {t.id: t.name for t in req.teachers}
    for g in req.groups:
        chosen = None
        for t in req.teachers:
            var = x.get((g.id, t.id))
            if var is not None and solver.Value(var):
                chosen = t
                break
        if chosen:
            allocations.append({
                "group_id": g.id, "group": g.id, "subject_id": g.subject_id,
                "subject_name": g.subject_name, "teacher_id": chosen.id,
                "teacher_name": chosen.name, "jp": g.jp
            })
            totals[chosen.id] += g.jp
        else:
            unallocated.append({"group_id": g.id, "subject_id": g.subject_id, "subject_name": g.subject_name})

    workload = []
    for t in req.teachers:
        total = totals[t.id]
        workload.append({
            "teacher_id": t.id, "teacher_name": teacher_names[t.id],
            "actual_jp": t.actual_jp, "projected_jp": total,
            "shortfall_to_24": max(0, req.min_jp-total),
            "remaining_to_36": max(0, req.max_jp-total),
            "status": "kurang" if total < req.min_jp else ("lebih" if total > req.max_jp else "memenuhi")
        })

    return {
        "solver": "OR-Tools CP-SAT",
        "status": "optimal" if status == cp_model.OPTIMAL else "feasible",
        "allocations": allocations,
        "unallocated_groups": unallocated,
        "workload": workload,
        "note": "Kelompok XI dibentuk dari permintaan siswa. Solver tidak membuat kelompok tambahan hanya untuk memenuhi JP guru."
    }
