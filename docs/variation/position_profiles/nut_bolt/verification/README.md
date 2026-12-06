# Nut & bolt verification

The current tested revision is `cc89ca43a0bc`. [Restore and transfer review](restore/README.md) · [Commands](restore/commands.json)

The published boundary campaign measured **272 accepted, 22 expected refusals and 0 mismatches in 294 requests**. Test code `69ec262c358ad23b2b7f6da6bdf46bc05661b608`. [Results, per-stage evidence and commands](final/README.md) · [Point ledger](final/points.csv) · [Boundary atlas](final/boundaries.pdf) · [Earlier campaign](previous-review.md)

## Joint requests by stage

The page's named-case filters show one input across applicable stages and profiles. Each refused reset records its typed cause and rollback. [Interactive lookup](../../../evidence/nut_bolt_workspace/boundary-review/index.html#points) · [Inputs](../joint_requests.json)

| Joint fixture | Stage | Wide | Rectangular |
| --- | --- | --- | --- |
| axis rim | SeatNut | [Accepted](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=SeatNut%2Fwide%2Fjoint%2F-%2Faxis%20rim) | [Accepted](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=SeatNut%2Frectangular%2Fjoint%2F-%2Faxis%20rim) |
| bounding-box corner | SeatNut | [Refused · axis_disc](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=SeatNut%2Fwide%2Fjoint%2F-%2Fbounding-box%20corner) | [Accepted](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=SeatNut%2Frectangular%2Fjoint%2F-%2Fbounding-box%20corner) |
| outer split versus receiving disc | SeatNut | [Refused · axis_disc](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=SeatNut%2Fwide%2Fjoint%2F-%2Fouter%20split%20versus%20receiving%20disc) | [Accepted](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=SeatNut%2Frectangular%2Fjoint%2F-%2Fouter%20split%20versus%20receiving%20disc) |
| axis rim | TurnNut | [Accepted](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=TurnNut%2Fwide%2Fjoint%2F-%2Faxis%20rim) | [Accepted](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=TurnNut%2Frectangular%2Fjoint%2F-%2Faxis%20rim) |
| bounding-box corner | TurnNut | [Refused · axis_disc](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=TurnNut%2Fwide%2Fjoint%2F-%2Fbounding-box%20corner) | [Accepted](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=TurnNut%2Frectangular%2Fjoint%2F-%2Fbounding-box%20corner) |
| outer split versus receiving disc | TurnNut | [Refused · axis_disc](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=TurnNut%2Fwide%2Fjoint%2F-%2Fouter%20split%20versus%20receiving%20disc) | [Accepted](../../../evidence/nut_bolt_workspace/boundary-review/index.html#sample=TurnNut%2Frectangular%2Fjoint%2F-%2Fouter%20split%20versus%20receiving%20disc) |

A dash marks an untested stage/profile combination for that fixture. Each link identifies the exact request for the named stage.

## Native actions and physical transfer

The receiver checks the bolt's measured lock, the loose nut's bottom ring and motion, or the engaged nut's position on the axis. A settled boundary preset includes its small measured XY drift. Physical restore matched in 9/9 cases. Strict whole-state equality was 0/9 after rebasing the fresh episode clock. Same-frame rereads and the next physical step have their own counter measurements. [Current action table](final/README.md#native-actions-and-physical-transfer)
