# Furniture assembly verification

The current tested revision is `3db74feaafb2`. [Restore and transfer review](restore/README.md) · [Commands](restore/commands.json)

The published boundary campaign measured **407 accepted, 8 expected refusals and 0 mismatches in 415 requests**. Test code `5b0e2dd2c71c6215819f2229bb3938d91dcd7c23`. [Results, per-stage evidence and commands](final/README.md) · [Point ledger](final/points.csv) · [Boundary atlas](final/boundaries.pdf) · [Earlier campaign](previous-review.md)

## Joint requests by stage

The page's named-case filters show one input across applicable stages and profiles. Each refused reset records its typed cause and rollback. [Interactive lookup](../../../evidence/furniture_workspace/boundary-review/index.html#points) · [Inputs](../joint_requests.json)

| Joint fixture | Stage | Wide | Rectangular |
| --- | --- | --- | --- |
| rack at receiving-zone edge | LayFlatPanel | [Refused · clearance:rack/receiving zone](../../../evidence/furniture_workspace/boundary-review/index.html#sample=LayFlatPanel%2Fwide%2Fjoint%2F-%2Frack%20at%20receiving-zone%20edge) | [Refused · clearance:rack/receiving zone](../../../evidence/furniture_workspace/boundary-review/index.html#sample=LayFlatPanel%2Frectangular%2Fjoint%2F-%2Frack%20at%20receiving-zone%20edge) |
| rack at receiving-zone edge | InsertRail | [Accepted](../../../evidence/furniture_workspace/boundary-review/index.html#sample=InsertRail%2Fwide%2Fjoint%2F-%2Frack%20at%20receiving-zone%20edge) | [Accepted](../../../evidence/furniture_workspace/boundary-review/index.html#sample=InsertRail%2Frectangular%2Fjoint%2F-%2Frack%20at%20receiving-zone%20edge) |
| panel-local rail at minus seven degrees | InsertRail | [Accepted](../../../evidence/furniture_workspace/boundary-review/index.html#sample=InsertRail%2Fwide%2Fjoint%2F-%2Fpanel-local%20rail%20at%20minus%20seven%20degrees) | — |
| rack at receiving-zone edge | FastenScrew | [Accepted](../../../evidence/furniture_workspace/boundary-review/index.html#sample=FastenScrew%2Fwide%2Fjoint%2F-%2Frack%20at%20receiving-zone%20edge) | [Accepted](../../../evidence/furniture_workspace/boundary-review/index.html#sample=FastenScrew%2Frectangular%2Fjoint%2F-%2Frack%20at%20receiving-zone%20edge) |

A dash marks an untested stage/profile combination for that fixture. Each link identifies the exact request for the named stage.

## Native actions and physical transfer

Transfer checks the actual loose rail before insertion and the seated rail before fastening. The source can meet its native condition while the receiving pose is refused. The rail can transfer near the edge when its entire footprint fits. On the same supported web, turning the wing 90° produced 12.035 mm of overhang at the table and 11.999 mm of overlap beside the panel. The three-stage tape covers its named request. [Current action table](final/README.md#native-actions-and-physical-transfer)
