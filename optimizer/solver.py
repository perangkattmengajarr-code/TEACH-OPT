from typing import List
from fastapi import HTTPException
from pydantic import BaseModel, Field
from ortools.sat.python import cp_model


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
    min_jp: int = Field(default=24, gt=0)
    max_jp: int = Field(default=36, gt=0)


def optimize(req: OptimizeRequest):
    if req.max_jp < req.min_jp:
        raise HTTPException(status_code=400, detail="Rentang JP tidak valid")
    if len(req.groups) > 500 or len(req.teachers) > 300:
        raise HTTPException(status_code=413, detail="Ukuran simulasi melebihi batas aman")

    model = cp_model.CpModel()
    x = {}
    unassigned = {}
    load_expr = {}

    # JP aktual merupakan baseline terkunci. Solver hanya menambahkan
    # kelompok simulasi yang memenuhi kompetensi guru.
    for teacher in req.teachers:
        load_expr[teacher.id] = teacher.actual_jp
        for group in req.groups:
            if group.subject_id in teacher.qualified_subject_ids:
                x[(group.id, teacher.id)] = model.NewBoolVar(
                    f"x_{group.id}_{teacher.id}"
                )
                load_expr[teacher.id] += group.jp * x[(group.id, teacher.id)]

        # Hard cap applies to new allocations. If the locked actual baseline
        # is already above max_jp, preserve it and assign no new group.
        if teacher.actual_jp <= req.max_jp:
            model.Add(load_expr[teacher.id] <= req.max_jp)

    for group in req.groups:
        eligible = [
            x[(group.id, teacher.id)]
            for teacher in req.teachers
            if (group.id, teacher.id) in x
        ]
        unassigned[group.id] = model.NewBoolVar(f"unassigned_{group.id}")
        model.Add(sum(eligible) + unassigned[group.id] == 1)

    shortfalls = []
    for teacher in req.teachers:
        short = model.NewIntVar(0, req.min_jp, f"shortfall_{teacher.id}")
        model.Add(short >= req.min_jp - load_expr[teacher.id])
        shortfalls.append(short)

    # Do not invent groups to fill teacher hours. First minimize unassigned
    # student-driven groups, then reduce shortfalls to the 24 JP target.
    model.Minimize(100000 * sum(unassigned.values()) + 100 * sum(shortfalls))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    solver.parameters.num_search_workers = 4
    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise HTTPException(
            status_code=422,
            detail="Solver tidak menemukan solusi yang layak untuk data simulasi ini",
        )

    allocations = []
    unallocated = []
    totals = {teacher.id: teacher.actual_jp for teacher in req.teachers}
    names = {teacher.id: teacher.name for teacher in req.teachers}

    for group in req.groups:
        selected = None
        for teacher in req.teachers:
            var = x.get((group.id, teacher.id))
            if var is not None and solver.Value(var):
                selected = teacher
                break

        if selected:
            allocations.append({
                "group_id": group.id,
                "group": group.id,
                "subject_id": group.subject_id,
                "subject_name": group.subject_name,
                "teacher_id": selected.id,
                "teacher_name": selected.name,
                "jp": group.jp,
            })
            totals[selected.id] += group.jp
        else:
            unallocated.append({
                "group_id": group.id,
                "subject_id": group.subject_id,
                "subject_name": group.subject_name,
                "reason": "Tidak ada guru kompeten dengan kapasitas JP yang mencukupi",
            })

    workload = []
    for teacher in req.teachers:
        total = totals[teacher.id]
        workload.append({
            "teacher_id": teacher.id,
            "teacher_name": names[teacher.id],
            "actual_jp": teacher.actual_jp,
            "projected_jp": total,
            "shortfall_to_24": max(0, req.min_jp - total),
            "remaining_to_36": max(0, req.max_jp - total),
            "status": "kurang" if total < req.min_jp else (
                "lebih" if total > req.max_jp else "memenuhi"
            ),
        })

    return {
        "solver": "OR-Tools CP-SAT",
        "status": "optimal" if status == cp_model.OPTIMAL else "feasible",
        "allocations": allocations,
        "unallocated_groups": unallocated,
        "workload": workload,
        "note": (
            "Kelompok dibentuk berdasarkan permintaan siswa. Data aktual "
            "tetap terkunci; solver tidak membuat kelompok tambahan untuk "
            "memenuhi JP guru. Batas 36 JP berlaku untuk alokasi simulasi baru."
        ),
    }
