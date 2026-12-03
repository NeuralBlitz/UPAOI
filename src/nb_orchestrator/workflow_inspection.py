"""Inspect a host-provided workflow without dispatching any adapter."""
from .engine import Engine
def inspect_workflow(workflow):
    ordered=Engine.ordered(workflow)
    depths={}
    for step in ordered:
        depths[step.step_id]=1+max((depths[d] for d in step.depends_on),default=0)
    return {"steps":len(ordered),"edges":sum(len(s.depends_on) for s in ordered),
            "critical_path_steps":max(depths.values()),"capabilities":sorted({s.capability_id for s in ordered}),
            "agents":sorted({s.agent_id for s in ordered}),"dispatch_performed":False}
