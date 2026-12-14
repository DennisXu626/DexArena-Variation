# Office desk verification

[December 8 results and commands](../screen/README.md)


This archived campaign tested `f74607eff449`. [Restore and transfer review](restore/README.md) · [Commands](restore/commands.json)

The published boundary campaign measured **529 accepted, 7 expected refusals and 0 mismatches in 536 requests**. Test code `a7a29ba2eb888c50dde324727f5f2238ec34ef01`. [Results, per-stage evidence and commands](final/README.md) · [Point ledger](final/points.csv) · [Boundary atlas](final/boundaries.pdf) · [Earlier campaign](previous-review.md)

## Joint requests by stage

The page's named-case filters show one input across applicable stages and profiles. Each refused reset records its typed cause and rollback. [Interactive lookup](../../../evidence/office_workspace/boundary-review/archive-20261207.html#points) · [Inputs](../joint_requests.json)

| Joint fixture | Stage | Wide | Rectangular |
| --- | --- | --- | --- |
| Outer laptop at 180 mm, centre Y, +30° | OpenLaptop | [Accepted](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=OpenLaptop%2Fwide%2Fjoint%2F-%2Fregular%20neighbours%20positive) | [Refused · desk_component](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=OpenLaptop%2Frectangular%2Fjoint%2F-%2Fouter%20beyond%20rectangle) |
| regular neighbours negative | OpenLaptop | [Accepted](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=OpenLaptop%2Fwide%2Fjoint%2F-%2Fregular%20neighbours%20negative) | — |
| zero at 180 mm | OpenLaptop | [Refused · outer_heading](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=OpenLaptop%2Fwide%2Fjoint%2F-%2Fzero%20at%20180%20mm) | — |
| changed outer neighbour | OpenLaptop | [Refused · outer_neighbours](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=OpenLaptop%2Fwide%2Fjoint%2F-%2Fchanged%20outer%20neighbour) | — |
| core at zero yaw | OpenLaptop | — | [Accepted](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=OpenLaptop%2Frectangular%2Fjoint%2F-%2Fcore%20at%20zero%20yaw) |
| Outer laptop at 180 mm, centre Y, +30° | TypeKeys | [Refused · desk_component](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=TypeKeys%2Fwide%2Fjoint%2F-%2Flaptop%20outer%20strip%20on%20this%20stage) | [Refused · desk_component](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=TypeKeys%2Frectangular%2Fjoint%2F-%2Flaptop%20outer%20strip%20on%20this%20stage) |
| Outer laptop at 180 mm, centre Y, +30° | ClickMouse | [Refused · desk_component](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=ClickMouse%2Fwide%2Fjoint%2F-%2Flaptop%20outer%20strip%20on%20this%20stage) | [Refused · desk_component](../../../evidence/office_workspace/boundary-review/archive-20261207.html#sample=ClickMouse%2Frectangular%2Fjoint%2F-%2Flaptop%20outer%20strip%20on%20this%20stage) |

A dash marks an untested stage/profile combination for that fixture. Each link identifies the exact request for the named stage.

## Native actions and physical transfer

Each heading uses its own frozen 300-step tape at X = 180 mm, seed 17. Removing the last 12 commands challenges each previously successful point independently. Four of ten outer-edge tapes reached terminal native success. Six sampled placements remain open action cases. These ten trials measure these commands at one seed. [Current action table](final/README.md#native-actions-and-physical-transfer)
