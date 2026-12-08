"""Public catalogue and workshop supervision commands."""
from domain import props, relations, scenes, setup, walkthrough

ALL=("viewer","operator","admin")
STAFF=("operator","admin")
ADMIN=("admin",)
OPERATIONS={
    "register-prop":(props.register,STAFF),
    "measure-prop":(props.measure,STAFF),
    "condition-prop":(props.change_state,STAFF),
    "measurement-differences":(props.discrepancies,STAFF),
    "prop-card":(props.card,ALL),
    "missing-prop-specs":(props.missing_specs,STAFF),
    "add-rehearsal-scene":(scenes.reserve_scene,STAFF),
    "set-blocking-position":(scenes.place,STAFF),
    "sign-blocking":(scenes.sign,ADMIN),
    "revise-blocking":(scenes.open_revision,ADMIN),
    "rehearsal-calendar":(scenes.upcoming,STAFF),
    "scene-story":(scenes.story,ALL),
    "review-likeness":(relations.amend,ADMIN),
    "candidate-neighbourhood":(relations.graph_preview,ALL),
    "likeness-history":(relations.review_history,STAFF),
    "reachable-prop-specs":(relations.reachable_specs,STAFF),
    "pending-likeness":(relations.pending_edges,STAFF),
    "preview-stage-layout":(setup.preview,ALL),
    "propose-stage-layout":(setup.issue,STAFF),
    "position-candidates":(setup.choice_matrix,STAFF),
    "cross-scene-conflicts":(setup.conflicts,STAFF),
    "show-arrangement":(setup.describe,STAFF),
    "witness-floor-check":(walkthrough.witness,STAFF),
    "lock-scene-arrangement":(walkthrough.lock,ADMIN),
    "strike-scene":(walkthrough.strike,STAFF),
    "floor-plan-at":(walkthrough.floor_plan,STAFF),
    "pending-walkthroughs":(walkthrough.pending_walkthroughs,STAFF),
    "walkthrough-checklist":(walkthrough.checklist,STAFF),
    "walkthrough-status":(walkthrough.status,STAFF),
}
NO_REPLAY={key for key,(_,roles) in OPERATIONS.items() if roles==ALL}|{
    "pending-likeness","show-arrangement","walkthrough-status","missing-prop-specs",
    "likeness-history","reachable-prop-specs","floor-plan-at","walkthrough-checklist",
    "measurement-differences","rehearsal-calendar","position-candidates","cross-scene-conflicts",
    "pending-walkthroughs"
}
